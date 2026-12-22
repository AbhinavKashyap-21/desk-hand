"""Numbers for the overview page, worked out from the recorded runs and decisions."""

import json
import sqlite3
from collections import Counter
from statistics import median


def overview(conn: sqlite3.Connection) -> dict:
    # A proposal that a newer run replaced was never decided on, so it is left out.
    proposals = [
        (json.loads(r["body"]), r["status"])
        for r in conn.execute("SELECT body, status FROM proposals WHERE status != 'superseded'")
    ]
    caught = Counter(
        problem
        for r in conn.execute("SELECT output FROM steps WHERE kind = 'check' AND ok = 0")
        for problem in json.loads(r["output"]).get("problems", [])
    )
    paid = conn.execute(
        "SELECT coalesce(sum(amount_cents), 0) FROM ledger WHERE proposal_id IS NOT NULL"
    ).fetchone()[0]
    return {
        "decisions": Counter(status for _, status in proposals),
        "actions": Counter(body["action"] for body, _ in proposals),
        "paid_cents": paid,
        "caught": [{"problem": p, "times": n} for p, n in caught.most_common(5)],
        "agents": [
            _agent(conn, r["agent"], r["model"])
            for r in conn.execute(
                "SELECT DISTINCT agent, model FROM runs WHERE status != 'running' "
                "ORDER BY model IS NULL, model"
            )
        ],
    }


def _agent(conn: sqlite3.Connection, agent: str, model: str | None) -> dict:
    runs = conn.execute(
        "SELECT id, duration_ms, cost_usd FROM runs "
        "WHERE agent = ? AND model IS ? AND status != 'running'",
        (agent, model),
    ).fetchall()
    decided = Counter(
        r["status"]
        for r in conn.execute(
            "SELECT p.status FROM proposals p JOIN runs r ON r.id = p.run_id "
            "WHERE r.agent = ? AND r.model IS ?",
            (agent, model),
        )
    )
    sent_back = conn.execute(
        "SELECT count(*) FROM steps s JOIN runs r ON r.id = s.run_id "
        "WHERE r.agent = ? AND r.model IS ? AND s.kind = 'check' AND s.ok = 0",
        (agent, model),
    ).fetchone()[0]
    return {
        "agent": agent,
        "model": model,
        "runs": len(runs),
        "median_ms": round(median(r["duration_ms"] for r in runs)),
        "mean_cost_usd": sum(r["cost_usd"] for r in runs) / len(runs),
        "total_cost_usd": sum(r["cost_usd"] for r in runs),
        "approved": decided["approved"],
        "rejected": decided["rejected"],
        "sent_back": sent_back,
    }
