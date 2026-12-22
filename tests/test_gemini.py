"""The Google SDK builds the real requests here. Only the network is replaced."""

import json

import httpx
import pytest
from google import genai
from google.genai import types

from deskhand import config, runner
from deskhand.agents import gemini
from deskhand.agents.gemini import GeminiAgent, Pacer, plain_schema
from deskhand.models import Proposal
from tests.helpers import SOCKS, add_ticket


@pytest.fixture(autouse=True)
def no_pacing(monkeypatch):
    monkeypatch.setattr(gemini, "_pacer", Pacer(0))


def call(name, args, id="c1", **extra):
    return {"functionCall": {"id": id, "name": name, "args": args}, **extra}


def answer(*parts, finish="STOP", **usage):
    return {
        "candidates": [
            {"content": {"role": "model", "parts": list(parts)}, "finishReason": finish}
        ],
        "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 100, **usage},
    }


def run(conn, *replies):
    seen = []

    def handle(request):
        seen.append(json.loads(request.content))
        reply = replies[min(len(seen), len(replies)) - 1]
        if isinstance(reply, int):
            error = {"error": {"code": reply, "message": "no", "status": "X"}}
            return httpx.Response(reply, json=error)
        return httpx.Response(200, json=reply)

    options = types.HttpOptions(httpx_client=httpx.Client(transport=httpx.MockTransport(handle)))
    client = genai.Client(api_key="test", http_options=options)
    ticket_id = add_ticket(conn)
    runner.claim(conn, ticket_id)
    run_id = runner.run(conn, ticket_id, GeminiAgent(client))
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    proposal = conn.execute("SELECT * FROM proposals").fetchone()
    return row, proposal, json.loads(proposal["body"]), seen


def test_looks_up_then_proposes(conn):
    first = answer(
        call("list_orders", {}, "a", thoughtSignature="c2ln"),
        call("get_order", {"order_id": "LO-1001"}, "b"),
    )
    row, proposal, body, seen = run(conn, first, answer(call("propose_action", SOCKS)))
    assert (row["status"], proposal["source"], body["amount_cents"]) == ("completed", "agent", 3600)

    _, model, results = seen[1]["contents"]
    # Gemini rejects the next request if its signature is missing or moved.
    assert [p.get("thoughtSignature") for p in model["parts"]] == ["c2ln", None]
    answers = [p["functionResponse"] for p in results["parts"]]
    assert [(a["id"], a["name"]) for a in answers] == [("a", "list_orders"), ("b", "get_order")]
    assert answers[1]["response"]["delivered_on"] == "2026-11-30"


def test_request_shape(conn):
    *_, seen = run(conn, answer(call("propose_action", SOCKS)))
    request = seen[0]
    assert request["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
    assert request["generationConfig"]["thinkingConfig"]["thinking_level"].lower() == config.EFFORT
    declared = {d["name"] for t in request["tools"] for d in t["functionDeclarations"]}
    assert "propose_action" in declared and len(declared) == 6


def test_cost_counts_thinking_and_cached_tokens(conn):
    reply = answer(
        call("propose_action", SOCKS), thoughtsTokenCount=400, cachedContentTokenCount=600
    )
    row, *_ = run(conn, reply)
    # $0.30 in, $2.50 out and $0.03 for the cached part, per million
    assert row["cost_usd"] == pytest.approx((400 * 0.30 + 500 * 2.50 + 600 * 0.03) / 1e6)
    assert (row["input_tokens"], row["output_tokens"]) == (1000, 500)


def test_a_garbled_answer_is_asked_for_again(conn):
    garbled = answer(finish="MALFORMED_FUNCTION_CALL")
    _, proposal, _, seen = run(conn, garbled, answer(call("propose_action", SOCKS)))
    assert proposal["source"] == "agent"
    assert len(seen[1]["contents"]) == 1


@pytest.mark.parametrize(
    ("reply", "why"),
    [
        (answer(call("propose_action", {**SOCKS, "amount_cents": 1})), "broke a shop rule"),
        (answer(call("propose_action", SOCKS), finish="MAX_TOKENS"), "stopped early"),
        (answer(finish="SAFETY"), "declined"),
        ({"promptFeedback": {"blockReason": "SAFETY"}}, "declined"),
        (429, "limit was reached"),
        (400, "Check the API key"),
        (503, "returned an error (503)"),
    ],
)
def test_every_dead_end_becomes_an_escalation(conn, reply, why):
    _, proposal, body, _ = run(conn, reply)
    assert (proposal["source"], body["action"]) == ("system", "escalate")
    assert why in body["summary"]


def test_schema_has_no_references():
    text = json.dumps(plain_schema(Proposal.model_json_schema()))
    assert "$ref" not in text and "$defs" not in text
    assert '"sku"' in text and '"store_credit"' in text


def test_pacer_spaces_requests_out(monkeypatch):
    waits = []
    monkeypatch.setattr(gemini.time, "sleep", waits.append)
    monkeypatch.setattr(gemini.time, "monotonic", lambda: 100.0)
    pacer = Pacer(12)
    for _ in range(3):
        pacer.wait()
    assert waits == [0, 5, 10]
