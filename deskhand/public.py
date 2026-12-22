"""What a public copy needs: a private shop for each visitor, and a limit on live model runs."""

import re
import secrets
import sqlite3
import threading
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

from . import config, db, seed

COOKIE = "deskhand_visitor"
_ID = re.compile(r"[0-9a-f]{32}")
_lock = threading.Lock()


class Refused(Exception):
    """The request is over one of the public limits. The message is written for the visitor."""


def new_visitor() -> str:
    return secrets.token_hex(16)


def is_visitor(value: str | None) -> bool:
    return bool(value and _ID.fullmatch(value))


def shop_for(visitor: str) -> Path:
    """The visitor's own database. It is made on their first request, or again after a reset."""
    # The id becomes a file name, so anything but a plain id must never get here.
    if not is_visitor(visitor):
        raise ValueError("Not a visitor id")
    folder = config.DB_PATH.parent / "visitors"
    path = folder / f"{visitor}.db"
    with _lock:
        if not path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            _make_room(folder)
            # Built under another name, so a half-made shop is never opened.
            draft = path.with_suffix(".new")
            draft.unlink(missing_ok=True)
            seed.fresh_demo(draft).close()
            draft.replace(path)
        path.touch()  # shows which shops are still in use
    return path


def _make_room(folder: Path) -> None:
    """Drop the shops that have been unused for longest."""
    shops = sorted(folder.glob("*.db"), key=lambda p: p.stat().st_mtime)
    for old in shops[: max(0, len(shops) - config.MAX_VISITORS + 1)]:
        with suppress(OSError):
            old.unlink()


def _usage() -> sqlite3.Connection:
    conn = db.connect(config.DB_PATH.parent / "usage.db")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS live_runs (id INTEGER PRIMARY KEY, day TEXT, visitor TEXT)"
    )
    return conn


def _today() -> str:
    return datetime.now(UTC).date().isoformat()


def _left(conn: sqlite3.Connection, visitor: str) -> int:
    total, own = conn.execute(
        "SELECT count(*), coalesce(sum(visitor = ?), 0) FROM live_runs WHERE day = ?",
        (visitor, _today()),
    ).fetchone()
    return max(0, min(config.LIVE_RUNS_PER_DAY - total, config.LIVE_RUNS_PER_VISITOR - own))


def live_runs_left(visitor: str) -> int:
    conn = _usage()
    try:
        return _left(conn, visitor)
    finally:
        conn.close()


def take_live_run(visitor: str) -> int | None:
    """Count one live run against today's limits. Returns None when there are none left."""
    conn = _usage()
    try:
        conn.execute("BEGIN IMMEDIATE")
        taken = None
        if _left(conn, visitor):
            conn.execute("DELETE FROM live_runs WHERE day < ?", (_today(),))
            taken = conn.execute(
                "INSERT INTO live_runs (day, visitor) VALUES (?, ?)", (_today(), visitor)
            ).lastrowid
        conn.execute("COMMIT")
        return taken
    finally:
        conn.close()


def give_back(taken: int) -> None:
    """Return a run that never started."""
    conn = _usage()
    try:
        conn.execute("DELETE FROM live_runs WHERE id = ?", (taken,))
    finally:
        conn.close()


def check_room(conn: sqlite3.Connection, table: str) -> None:
    """Stop one visitor from filling the disk with tickets or runs."""
    if table == "tickets":
        count = conn.execute("SELECT count(*) FROM tickets WHERE id LIKE 'N-%'").fetchone()[0]
        if count >= config.MAX_WRITTEN_TICKETS:
            raise Refused("You have written as many tickets as this demo allows.")
    elif conn.execute("SELECT count(*) FROM runs").fetchone()[0] >= config.MAX_RUNS:
        raise Refused("You have used all the runs this demo allows.")
