"""Writes down what a run did: each model call, tool call and rule check, with time and cost."""

import json
import sqlite3
import time
from datetime import UTC, datetime
from typing import Any


def _dump(value: Any) -> str | None:
    return None if value is None else json.dumps(value, default=str)


class Recorder:
    def __init__(self, conn: sqlite3.Connection, ticket_id: str, agent: str, model: str | None):
        self.conn = conn
        self.cost_usd = 0.0
        self._start = time.perf_counter()
        self.run_id = conn.execute(
            "INSERT INTO runs (ticket_id, agent, model, status, started_at) "
            "VALUES (?, ?, ?, 'running', ?)",
            (ticket_id, agent, model, datetime.now(UTC).isoformat(timespec="seconds")),
        ).lastrowid

    def step(
        self, kind: str, name: str, *, started: float, input: Any = None, output: Any = None,
        ok: bool = True, input_tokens: int = 0, output_tokens: int = 0, cost_usd: float = 0.0,
    ) -> None:  # fmt: skip
        self.cost_usd += cost_usd
        self.conn.execute(
            "INSERT INTO steps (run_id, kind, name, input, output, ok, duration_ms, input_tokens, "
            "output_tokens, cost_usd) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                self.run_id, kind, name, _dump(input), _dump(output), int(ok),
                self._elapsed_ms(started), input_tokens, output_tokens, cost_usd,
            ),
        )  # fmt: skip

    def finish(self, status: str, error: str | None = None) -> None:
        cost, tokens_in, tokens_out = self.conn.execute(
            "SELECT coalesce(sum(cost_usd), 0), coalesce(sum(input_tokens), 0), "
            "coalesce(sum(output_tokens), 0) FROM steps WHERE run_id = ?",
            (self.run_id,),
        ).fetchone()
        self.conn.execute(
            "UPDATE runs SET status = ?, error = ?, duration_ms = ?, cost_usd = ?, "
            "input_tokens = ?, output_tokens = ? WHERE id = ?",
            (
                status,
                error,
                self._elapsed_ms(self._start),
                cost,
                tokens_in,
                tokens_out,
                self.run_id,
            ),
        )

    @staticmethod
    def _elapsed_ms(since: float) -> int:
        return round((time.perf_counter() - since) * 1000)
