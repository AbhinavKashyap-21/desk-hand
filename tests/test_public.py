import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from deskhand import api, config, db, public, recordings, runner, seed

from .helpers import SOCKS
from .test_api import run_baseline


class StandIn:
    """Proposes the right refund without calling a model."""

    name, model = "gemini", "gemini-test"

    def work(self, ticket, tools, recorder):
        tools.call("propose_action", SOCKS)


@pytest.fixture
def online(tmp_path, monkeypatch):
    """A public copy with a stand-in for Gemini. Returns a function that opens a new browser."""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "demo.db")
    monkeypatch.setattr(config, "RECORDINGS_DIR", tmp_path / "recordings")
    monkeypatch.setattr(config, "PUBLIC", True)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(api.agents, "make", lambda name: StandIn())

    def visit():
        client = TestClient(api.app)
        client.cookies.set(public.COOKIE, public.new_visitor())
        return client

    with TestClient(api.app):
        yield visit


def go(client, ticket="T-01", agent="gemini"):
    return client.post(f"/api/tickets/{ticket}/run", json={"agent": agent})


def settle(client, ticket="T-01"):
    for _ in range(100):
        body = client.get(f"/api/tickets/{ticket}").json()
        if body["ticket"]["status"] != "running":
            return body
        time.sleep(0.02)
    raise AssertionError("The run did not finish")


def make_recording():
    conn = seed.fresh()
    seed.add_ticket(conn, next(c for c in seed.load_cases() if c["id"] == "T-01"))
    runner.claim(conn, "T-01")
    recordings.save(
        "gemini", {"T-01": recordings.capture(conn, runner.run(conn, "T-01", StandIn()))}
    )


def test_visitors_cannot_see_or_change_each_other(online):
    a, b = online(), online()
    proposal = run_baseline(a, "T-01")["proposal"]
    a.post("/api/tickets", json={"sender": "x@example.com", "subject": "Mine", "body": "Hi"})
    url = f"/api/proposals/{proposal['id']}/approve"
    assert b.post(url, json={"reviewer": "Eve", "reply": "Ha"}).status_code == 409
    assert b.get("/api/tickets/N-1").status_code == 404
    assert b.get("/api/tickets/T-01").json()["ticket"]["status"] == "new"
    assert a.post(url, json={"reviewer": "Sam", "reply": "Ok"}).json()["status"] == "approved"


@pytest.mark.parametrize("cookie", [None, "", "../demo", "A" * 32, "a" * 32 + "\n", "a" * 33])
def test_the_api_needs_a_cookie_it_made(online, cookie):
    client = TestClient(api.app)
    headers = {} if cookie is None else {"cookie": f"{public.COOKIE}={cookie.strip()}."}
    assert client.get("/api/tickets", headers=headers).status_code == 400
    assert not (config.DB_PATH.parent / "visitors").exists()
    assert not public.is_visitor(cookie)


def test_live_runs_stop_at_the_visitor_and_daily_limits(online, monkeypatch):
    monkeypatch.setattr(config, "LIVE_RUNS_PER_VISITOR", 2)
    monkeypatch.setattr(config, "LIVE_RUNS_PER_DAY", 3)
    a, b, c = online(), online(), online()
    codes = []
    for client in (a, a, a, b, b, c):
        codes.append(go(client).status_code)
        settle(client)
    assert codes == [202, 202, 429, 202, 429, 429]
    assert c.get("/api/config").json()["public"]["live_runs_left"] == 0
    assert go(c, agent="baseline").status_code == 202


def test_a_ticket_that_is_busy_or_closed_costs_no_live_run(online):
    client = online()
    assert go(client, "nope").status_code == 409
    assert client.get("/api/config").json()["public"]["live_runs_left"] == 3
    assert go(client).status_code == 202  # and the slot was handed back
    settle(client)


def test_a_full_house_does_not_block_the_baseline(online):
    for _ in range(api.LIVE_AT_ONCE):
        assert api.live_slots.acquire(blocking=False)
    try:
        client = online()
        response = go(client)
        assert response.status_code == 429 and "Other visitors" in response.json()["detail"]
        assert client.get("/api/config").json()["public"]["live_runs_left"] == 3
        assert run_baseline(client, "T-01")["proposal"]
    finally:
        api.live_slots.release(api.LIVE_AT_ONCE)


def test_recorded_runs_need_no_key_and_are_reviewed_like_any_other(online, monkeypatch):
    make_recording()
    monkeypatch.setattr(config, "LIVE_RUNS_PER_DAY", 0)
    monkeypatch.delenv("GEMINI_API_KEY")
    client = online()
    shown = client.get("/api/config").json()
    assert shown["public"]["live"] == [] and shown["public"]["recorded"]["gemini"] == ["T-01"]
    assert next(a for a in shown["agents"] if a["name"] == "gemini")["missing"] is None
    assert go(client).json() == {"status": "recorded"}
    body = settle(client)
    assert body["run"]["recorded"] == 1 and body["runs"][0]["recorded"] == 1
    assert body["run"]["steps"][-1]["ok"]
    url = f"/api/proposals/{body['proposal']['id']}/approve"
    assert client.post(url, json={"reviewer": "Sam", "reply": "Ok"}).json()["problems"] == []
    assert client.get("/api/stats").json()["paid_cents"] == 3600
    assert go(client, "T-02").status_code == 429


def test_a_recording_takes_over_when_live_runs_are_used_up(online, monkeypatch):
    make_recording()
    monkeypatch.setattr(config, "LIVE_RUNS_PER_VISITOR", 1)
    client = online()
    assert go(client).json() == {"status": "running"}
    assert settle(client)["run"]["recorded"] == 0
    assert go(client).json() == {"status": "recorded"}


def test_one_visitor_cannot_fill_the_disk(online, monkeypatch):
    monkeypatch.setattr(config, "MAX_WRITTEN_TICKETS", 1)
    monkeypatch.setattr(config, "MAX_RUNS", 1)
    client = online()
    ticket = {"sender": "x@example.com", "subject": "Hi", "body": "Hi"}
    with ThreadPoolExecutor(8) as pool:
        sent = pool.map(lambda _: client.post("/api/tickets", json=ticket).status_code, range(8))
        assert sorted(sent) == [201] + [429] * 7
    run_baseline(client, "T-01")
    assert go(client, "T-02", "baseline").status_code == 429


def test_the_page_hands_out_one_private_cookie(online):
    client = TestClient(api.app, base_url="https://testserver")
    made = client.get("/").headers["set-cookie"]
    assert "HttpOnly" in made and "Secure" in made and "SameSite=lax" in made
    assert client.get("/api/tickets").status_code == 200
    assert "set-cookie" not in client.get("/").headers


def test_the_oldest_shops_make_room(online, monkeypatch):
    monkeypatch.setattr(config, "MAX_VISITORS", 2)
    for _ in range(4):
        assert online().get("/api/tickets").status_code == 200
        time.sleep(0.01)
    assert len(list((config.DB_PATH.parent / "visitors").glob("*.db"))) == 2


def test_a_database_from_an_earlier_version_still_opens(tmp_path):
    conn = db.connect(tmp_path / "old.db")
    conn.executescript(db.SCHEMA.replace(", recorded INTEGER NOT NULL DEFAULT 0", ""))
    db.upgrade(conn)
    db.upgrade(conn)
    assert "recorded" in {c["name"] for c in conn.execute("PRAGMA table_info(runs)")}


def test_saved_recordings_match_the_inbox():
    inbox = {c["id"] for c in seed.load_cases() if c.get("inbox")}
    for path in config.RECORDINGS_DIR.glob("*.json"):
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert set(saved) <= inbox
        assert all(r["run"]["status"] == "completed" for r in saved.values())
