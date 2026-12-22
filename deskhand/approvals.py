"""Approving and rejecting proposals. This is the only code that changes an order."""

import sqlite3
from datetime import date

from . import audit, config, rules
from .models import PAYOUTS, Action, Proposal


class NotPending(Exception):
    """Someone already decided on this proposal."""


class ManagerNeeded(Exception):
    """The amount is above what an ordinary reviewer can approve."""


def approve(
    conn: sqlite3.Connection, proposal_id: int, reviewer: str, *, is_manager: bool, reply: str
) -> list[str]:
    """Carry out a proposal. Returns the broken rules if it is no longer allowed.

    Everything happens in one write transaction. A second approval waits for the first, then finds
    the proposal is no longer pending, so the action cannot run twice.
    """
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = _pending(conn, proposal_id)
        if row["needs_manager"] and not is_manager:
            raise ManagerNeeded
        ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (row["ticket_id"],)).fetchone()
        proposal = Proposal.model_validate_json(row["body"]).model_copy(update={"reply": reply})

        # The order may have changed since the agent looked at it, so check again.
        broken = rules.check(
            conn, ticket["sender"], date.fromisoformat(ticket["received_on"]), proposal
        )
        if broken:
            problems = [v.message for v in broken]
            _close(conn, row, "blocked", "manual", reviewer, " ".join(problems))
        else:
            problems = []
            if proposal.action in PAYOUTS:
                _pay_out(conn, proposal_id, proposal)
            conn.execute(
                "UPDATE proposals SET body = ? WHERE id = ?",
                (proposal.model_dump_json(), proposal_id),
            )
            after = "manual" if proposal.action is Action.ESCALATE else "resolved"
            _close(conn, row, "approved", after, reviewer, proposal.action)
        conn.execute("COMMIT")
        return problems
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def reject(conn: sqlite3.Connection, proposal_id: int, reviewer: str, note: str) -> None:
    conn.execute("BEGIN IMMEDIATE")
    try:
        _close(conn, _pending(conn, proposal_id), "rejected", "manual", reviewer, note)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def _pending(conn: sqlite3.Connection, proposal_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM proposals WHERE id = ? AND status = 'pending'", (proposal_id,)
    ).fetchone()
    if row is None:
        raise NotPending(proposal_id)
    return row


def _close(conn, row, status: str, ticket_status: str, actor: str, detail: str) -> None:
    conn.execute("UPDATE proposals SET status = ? WHERE id = ?", (status, row["id"]))
    conn.execute("UPDATE tickets SET status = ? WHERE id = ?", (ticket_status, row["ticket_id"]))
    audit.write(conn, row["ticket_id"], row["id"], actor, status, detail)


def _pay_out(conn: sqlite3.Connection, proposal_id: int, p: Proposal) -> None:
    today = config.TODAY.isoformat()
    unit = dict(
        conn.execute("SELECT sku, unit_cents FROM order_lines WHERE order_id = ?", (p.order_id,))
    )
    if p.items:
        # One ledger row per item, so later checks know which items are already settled.
        is_replacement = p.action is Action.REPLACEMENT
        rows = [
            (i.sku, i.quantity, 0 if is_replacement else i.quantity * unit[i.sku]) for i in p.items
        ]
        if is_replacement:
            conn.executemany(
                "UPDATE products SET stock = stock - ? WHERE sku = ?",
                [(i.quantity, i.sku) for i in p.items],
            )
    else:
        rows = [(None, None, p.amount_cents)]
    conn.executemany(
        "INSERT INTO ledger (order_id, kind, reason, sku, quantity, amount_cents, created_on, "
        "proposal_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(p.order_id, p.action, p.reason, *row, today, proposal_id) for row in rows],
    )
    if p.action is Action.CANCEL_ORDER:
        conn.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (p.order_id,))
