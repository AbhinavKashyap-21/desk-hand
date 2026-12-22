"""An append-only record of who did what."""

import sqlite3


def write(conn: sqlite3.Connection, ticket_id: str, proposal_id: int | None, actor: str,
          event: str, detail: str | None = None) -> None:  # fmt: skip
    conn.execute(
        "INSERT INTO audit (ticket_id, proposal_id, actor, event, detail) VALUES (?, ?, ?, ?, ?)",
        (ticket_id, proposal_id, actor, event, detail),
    )
