import json

import pytest

from deskhand import config, policies, runner
from deskhand.agents.baseline import BaselineAgent
from deskhand.agents.claude import ClaudeAgent
from tests.helpers import SOCKS, add_ticket, message, scripted_client, tool_use


def run(conn, *replies, **ticket):
    client, seen = scripted_client(*replies)
    ticket_id = add_ticket(conn, **ticket)
    runner.claim(conn, ticket_id)
    run_id = runner.run(conn, ticket_id, ClaudeAgent(client))
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    proposal = conn.execute("SELECT * FROM proposals WHERE run_id = ?", (run_id,)).fetchone()
    return row, proposal, json.loads(proposal["body"]), seen


def test_looks_up_then_proposes(conn):
    row, proposal, body, seen = run(
        conn,
        message(
            tool_use("list_orders", {}, "a"), tool_use("get_order", {"order_id": "LO-1001"}, "b")
        ),
        message(tool_use("propose_action", SOCKS)),
    )
    assert (row["status"], proposal["source"], body["amount_cents"]) == ("completed", "agent", 3600)
    # Both results go back in one message, matched to their calls.
    results = seen[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["a", "b"]
    assert "Merino Socks" in results[1]["content"]
    kinds = [r["kind"] for r in conn.execute("SELECT kind FROM steps ORDER BY id")]
    assert kinds == ["model", "tool", "tool", "model", "check"]


def test_cost_is_added_up_from_token_counts(conn):
    first = message(tool_use("list_orders", {}), cache_creation_input_tokens=2000)
    second = message(tool_use("propose_action", SOCKS), cache_read_input_tokens=2000)
    row, *_ = run(conn, first, second)
    # $4 in, $20 out, $5 cache write and $0.20 cache read, per million
    expected = (2 * (1000 * 4 + 100 * 20) + 2000 * 5 + 2000 * 0.2) / 1e6
    assert row["cost_usd"] == pytest.approx(expected)
    assert (row["input_tokens"], row["output_tokens"]) == (6000, 200)


def test_a_broken_rule_goes_back_to_the_model(conn):
    greedy = {**SOCKS, "amount_cents": 90000}
    _, proposal, body, seen = run(
        conn,
        message(tool_use("propose_action", greedy)),
        message(tool_use("propose_action", SOCKS)),
    )
    result = seen[1]["messages"][-1]["content"][0]
    assert result["is_error"]
    assert "$36.00" in result["content"]
    assert (proposal["source"], body["amount_cents"]) == ("agent", 3600)


@pytest.mark.parametrize(
    ("replies", "why"),
    [
        ([message(tool_use("propose_action", {**SOCKS, "amount_cents": 1}))], "broke a shop rule"),
        ([message(tool_use("propose_action", {"action": "give_money"}))], "broke a shop rule"),
        ([message({"type": "text", "text": "Done"}, stop="end_turn")], "without a proposal"),
        ([message(stop="refusal")], "declined"),
        ([message(tool_use("propose_action", SOCKS), stop="max_tokens")], "stopped early"),
        ([message(tool_use("list_orders", {}))], "12 model calls"),
        ([message(tool_use("list_orders", {}), output_tokens=30_000)], "cost limit"),
        ([500], "returned an error"),
        ([401], "key was rejected"),
    ],
)
def test_every_dead_end_becomes_an_escalation(conn, replies, why):
    _, proposal, body, _ = run(conn, *replies)
    assert (proposal["source"], body["action"]) == ("system", "escalate")
    assert why in body["summary"]
    assert conn.execute("SELECT status FROM tickets").fetchone()[0] == "awaiting_review"


def test_cannot_read_another_customers_order(conn):
    *_, seen = run(
        conn,
        message(tool_use("get_order", {"order_id": "LO-1007"}, "a"), tool_use("track_shipment", {"order_id": "LO-1007"}, "b")),
        message(tool_use("propose_action", SOCKS)),
    )  # fmt: skip
    for result in seen[1]["messages"][-1]["content"]:
        assert result["is_error"]
        assert "not found" in result["content"]


def test_request_shape(conn):
    *_, seen = run(conn, message(tool_use("propose_action", SOCKS)))
    request = seen[0]
    assert request["model"] == config.MODEL
    assert not {"temperature", "top_p", "tool_choice"} & request.keys()
    assert all(
        t["strict"] and t["input_schema"]["additionalProperties"] is False for t in request["tools"]
    )


@pytest.mark.parametrize(
    ("query", "section"),
    [
        ("return unused item refund window", "RET-1"),
        ("store credit after 30 days", "RET-2"),
        ("final sale return", "RET-3"),
        ("item arrived damaged", "DMG-1"),
        ("warranty defect replacement", "WAR-1"),
        ("replacement out of stock", "WAR-2"),
        ("lost parcel tracking not moving", "SHP-1"),
        ("late delivery shipping fee", "SHP-2"),
        ("cancel order", "CAN-1"),
        ("international shipping countries", "SHP-4"),
        ("legal action injury", "SVC-1"),
        ("too many refunds", "SVC-2"),
    ],
)
def test_policy_search_finds_the_section(query, section):
    assert section in [s.id for s in policies.search(query)]


def test_baseline_handles_a_simple_return(conn):
    ticket_id = add_ticket(conn, body="I want to return the socks from LO-1001, refund please")
    runner.claim(conn, ticket_id)
    runner.run(conn, ticket_id, BaselineAgent())
    body = json.loads(conn.execute("SELECT body FROM proposals").fetchone()[0])
    assert (body["action"], body["amount_cents"]) == ("refund", 3600)


def test_a_ticket_can_only_be_claimed_once(conn):
    ticket_id = add_ticket(conn)
    runner.claim(conn, ticket_id)
    with pytest.raises(runner.TicketBusy):
        runner.claim(conn, ticket_id)
    runner.recover(conn)
    runner.claim(conn, ticket_id)
