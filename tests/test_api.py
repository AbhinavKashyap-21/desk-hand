import time

import pytest
from fastapi.testclient import TestClient

from deskhand import api, config


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "demo.db")
    for name in (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_PROFILE",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    for name in ("HOME", "USERPROFILE"):  # hides any saved login
        monkeypatch.setenv(name, str(tmp_path))
    with TestClient(api.app) as c:
        yield c


def run_baseline(client, ticket_id):
    assert (
        client.post(f"/api/tickets/{ticket_id}/run", json={"agent": "baseline"}).status_code == 202
    )
    for _ in range(100):
        body = client.get(f"/api/tickets/{ticket_id}").json()
        if body["ticket"]["status"] != "running":
            return body
        time.sleep(0.02)
    raise AssertionError("The run did not finish")


def test_run_approve_and_approve_again(client):
    body = run_baseline(client, "T-01")
    assert body["proposal"]["amount_cents"] == 3600
    assert body["run"]["steps"][-1]["kind"] == "check"
    url = f"/api/proposals/{body['proposal']['id']}/approve"
    ok = client.post(url, json={"reviewer": "Sam", "reply": "Done"})
    assert ok.json() == {"status": "approved", "problems": []}
    assert client.post(url, json={"reviewer": "Sam", "reply": "Done"}).status_code == 409
    after = client.get("/api/tickets/T-01").json()
    assert after["ticket"]["status"] == "resolved"
    assert [a["event"] for a in after["audit"]] == ["proposed", "approved"]
    # A closed ticket cannot be run again.
    assert client.post("/api/tickets/T-01/run", json={"agent": "baseline"}).status_code == 409


def test_claude_needs_a_key(client):
    response = client.post("/api/tickets/T-01/run", json={"agent": "claude"})
    assert response.status_code == 409
    assert client.get("/api/tickets/T-01").json()["ticket"]["status"] == "new"


@pytest.mark.parametrize(
    ("agent", "key"), [("claude", "ANTHROPIC_API_KEY"), ("gemini", "GEMINI_API_KEY")]
)
def test_an_api_key_turns_a_model_on(client, monkeypatch, agent, key):
    def missing():
        listed = client.get("/api/config").json()["agents"]
        return next(a["missing"] for a in listed if a["name"] == agent)

    assert missing()
    monkeypatch.setenv(key, "test")
    assert missing() is None


def test_unknown_ticket(client):
    assert client.get("/api/tickets/nope").status_code == 404


def test_evals_come_from_saved_results(client):
    assert all(
        r["complete"] and r["summary"]["all"]["tickets"] == 50
        for r in client.get("/api/evals").json()
    )


def test_write_a_ticket_and_run_it(client):
    maya = next(c for c in client.get("/api/customers").json() if c["name"] == "Maya Torres")
    assert maya["orders"][0]["id"] == "LO-1001"
    ticket = {
        "sender": maya["email"],
        "subject": "Socks",
        "body": "Unopened. Refund LO-1001 socks.",
    }
    ids = [client.post("/api/tickets", json=ticket).json()["id"] for _ in range(2)]
    assert ids == ["N-1", "N-2"]
    assert [t["id"] for t in client.get("/api/tickets").json()][:3] == ["N-2", "N-1", "T-01"]
    assert run_baseline(client, "N-1")["customer"]["name"] == "Maya Torres"
    assert client.post("/api/tickets", json={**ticket, "body": ""}).status_code == 422


def test_runs_are_kept_for_comparison_and_replay(client):
    run_baseline(client, "T-01")
    runs = run_baseline(client, "T-01")["runs"]
    assert [r["outcome"]["amount_cents"] for r in runs] == [3600, 3600]
    first = client.get(f"/api/runs/{runs[0]['id']}").json()
    assert first["steps"][-1]["name"] == "propose_action"
    assert client.get("/api/runs/999").status_code == 404


def test_overview(client):
    empty = client.get("/api/stats").json()
    assert empty["agents"] == [] and empty["paid_cents"] == 0
    run_baseline(client, "T-01")
    proposal = run_baseline(client, "T-01")["proposal"]
    run_baseline(client, "T-09")  # tries a final sale item twice before it gives up
    client.post(f"/api/proposals/{proposal['id']}/approve", json={"reviewer": "Sam", "reply": "Ok"})
    s = client.get("/api/stats").json()
    assert s["decisions"] == {"approved": 1, "pending": 1}  # the replaced proposal is left out
    assert s["paid_cents"] == 3600
    assert s["caught"][0]["times"] == 2
    [agent] = s["agents"]
    assert (agent["runs"], agent["approved"], agent["sent_back"]) == (3, 1, 2)
