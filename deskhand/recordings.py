"""Real model runs saved to a file, so the public demo can show them without calling a model.

`python -m evals.record --agent gemini` makes them.
"""

import json
import sqlite3
from pathlib import Path

from . import audit, config

_RUN = (
    "agent", "model", "status", "error", "started_at", "duration_ms",
    "cost_usd", "input_tokens", "output_tokens",
)  # fmt: skip
_STEP = (
    "kind", "name", "input", "output", "ok", "duration_ms",
    "input_tokens", "output_tokens", "cost_usd",
)  # fmt: skip
_PROPOSAL = ("body", "source", "needs_manager")


def path_for(agent: str) -> Path:
    return config.RECORDINGS_DIR / f"{agent}.json"


def load(agent: str) -> dict[str, dict]:
    """The recorded runs of an agent, by ticket id."""
    path = path_for(agent)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save(agent: str, runs: dict[str, dict]) -> None:
    path = path_for(agent)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(dict(sorted(runs.items())), indent=1, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")


def _pick(row: sqlite3.Row, names: tuple[str, ...]) -> dict:
    return {n: row[n] for n in names}


def capture(conn: sqlite3.Connection, run_id: int) -> dict:
    """Everything the review screen shows about a finished run."""
    run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    proposal = conn.execute("SELECT * FROM proposals WHERE run_id = ?", (run_id,)).fetchone()
    steps = conn.execute("SELECT * FROM steps WHERE run_id = ? ORDER BY id", (run_id,))
    return {
        "run": _pick(run, _RUN),
        "steps": [_pick(s, _STEP) for s in steps],
        "proposal": _pick(proposal, _PROPOSAL),
    }


def _insert(conn: sqlite3.Connection, table: str, row: dict) -> int:
    # Names come from the tuples above and the calls below, never from a request.
    marks = ", ".join("?" * len(row))
    sql = f"INSERT INTO {table} ({', '.join(row)}) VALUES ({marks})"
    return conn.execute(sql, tuple(row.values())).lastrowid


def play(conn: sqlite3.Connection, ticket_id: str, recording: dict) -> int:
    """Put a recorded run on a claimed ticket. Its proposal is reviewed like any other."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        run = _pick(recording["run"], _RUN)
        run_id = _insert(conn, "runs", {**run, "ticket_id": ticket_id, "recorded": 1})
        for step in recording["steps"]:
            _insert(conn, "steps", {**_pick(step, _STEP), "run_id": run_id})
        proposal = _pick(recording["proposal"], _PROPOSAL)
        proposal_id = _insert(
            conn, "proposals", {**proposal, "run_id": run_id, "ticket_id": ticket_id}
        )
        conn.execute("UPDATE tickets SET status = 'awaiting_review' WHERE id = ?", (ticket_id,))
        action = json.loads(proposal["body"])["action"]
        audit.write(conn, ticket_id, proposal_id, run["agent"], "proposed", action)
        conn.execute("COMMIT")
        return run_id
    except BaseException:
        conn.execute("ROLLBACK")
        raise
