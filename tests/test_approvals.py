from concurrent.futures import ThreadPoolExecutor

import pytest

from deskhand import approvals, db, runner, seed
from deskhand.agents.claude import ClaudeAgent
from tests.helpers import SOCKS, add_ticket, message, scripted_client, tool_use

TENT = {
    **SOCKS, "reason": "lost_in_transit", "order_id": "LO-1007", "items": [], "amount_cents": 26100,
}  # fmt: skip


def propose(conn, args, sender="maya.torres", id="T-1") -> int:
    client, _ = scripted_client(message(tool_use("propose_action", args)))
    add_ticket(conn, sender=sender, id=id)
    runner.claim(conn, id)
    runner.run(conn, id, ClaudeAgent(client))
    return conn.execute("SELECT max(id) FROM proposals").fetchone()[0]


def approve(conn, proposal_id, manager=False, reply="Hi"):
    return approvals.approve(conn, proposal_id, "sam", is_manager=manager, reply=reply)


def payouts(conn, order):
    rows = conn.execute("SELECT kind, amount_cents FROM ledger WHERE order_id = ?", (order,))
    return [tuple(r) for r in rows]


def status(conn, table):
    return conn.execute(f"SELECT status FROM {table} ORDER BY rowid DESC").fetchone()[0]


def test_nothing_is_paid_before_approval(conn):
    proposal_id = propose(conn, SOCKS)
    assert payouts(conn, "LO-1001") == []
    assert approve(conn, proposal_id, reply="Edited reply") == []
    assert payouts(conn, "LO-1001") == [("refund", 3600)]
    assert (status(conn, "proposals"), status(conn, "tickets")) == ("approved", "resolved")
    assert "Edited reply" in conn.execute("SELECT body FROM proposals").fetchone()[0]


def test_reject_changes_no_order(conn):
    approvals.reject(conn, propose(conn, SOCKS), "sam", "Ask for a photo")
    assert payouts(conn, "LO-1001") == []
    assert status(conn, "tickets") == "manual"
    last = conn.execute("SELECT actor, event, detail FROM audit ORDER BY id DESC").fetchone()
    assert tuple(last) == ("sam", "rejected", "Ask for a photo")


def test_large_refund_needs_a_manager(conn):
    proposal_id = propose(conn, TENT, "hannah.weiss")
    with pytest.raises(approvals.ManagerNeeded):
        approve(conn, proposal_id)
    assert payouts(conn, "LO-1007") == []
    assert approve(conn, proposal_id, manager=True) == []
    assert payouts(conn, "LO-1007") == [("refund", 26100)]


def test_blocked_when_the_order_changed_after_the_proposal(conn):
    first, second = propose(conn, SOCKS, id="T-1"), propose(conn, SOCKS, id="T-2")
    assert approve(conn, first) == []
    problems = approve(conn, second)
    assert any("already been refunded" in p for p in problems)
    assert payouts(conn, "LO-1001") == [("refund", 3600)]
    assert status(conn, "proposals") == "blocked"


def test_a_refunded_lost_parcel_cannot_be_refunded_again_after_it_turns_up(conn):
    approve(conn, propose(conn, TENT, "hannah.weiss"), manager=True)
    conn.execute(
        "UPDATE orders SET status = 'delivered', delivered_on = '2026-12-14' WHERE id = 'LO-1007'"
    )
    returned = {
        **TENT,
        "reason": "change_of_mind",
        "items": [{"sku": "TNT-2P", "quantity": 1}],
        "amount_cents": 24900,
    }
    propose(conn, returned, "hannah.weiss", id="T-2")
    assert conn.execute("SELECT source FROM proposals ORDER BY id DESC").fetchone()[0] == "system"


def test_replacement_uses_stock_and_cancel_closes_the_order(conn):
    replace = {
        **SOCKS, "action": "replacement", "reason": "defect", "order_id": "LO-1006",
        "items": [{"sku": "STV-01", "quantity": 1}], "amount_cents": None,
    }  # fmt: skip
    assert approve(conn, propose(conn, replace, "samuel.ortiz")) == []
    assert conn.execute("SELECT stock FROM products WHERE sku = 'STV-01'").fetchone()[0] == 24
    cancel = {
        **SOCKS, "action": "cancel_order", "reason": "cancellation", "order_id": "LO-1033",
        "items": [], "amount_cents": 10050,
    }  # fmt: skip
    assert approve(conn, propose(conn, cancel, "ryan.walsh", id="T-2")) == []
    order = conn.execute("SELECT status FROM orders WHERE id = 'LO-1033'").fetchone()
    assert order[0] == "cancelled"


def test_ten_clicks_at_once_pay_out_once(tmp_path):
    path = tmp_path / "shop.db"
    proposal_id = propose(seed.fresh(path), SOCKS)

    def click(_):
        conn = db.connect(path)
        try:
            approve(conn, proposal_id)
            return "paid"
        except approvals.NotPending:
            return "too late"
        finally:
            conn.close()

    with ThreadPoolExecutor(10) as pool:
        outcomes = list(pool.map(click, range(10)))
    assert outcomes.count("paid") == 1
    assert payouts(db.connect(path), "LO-1001") == [("refund", 3600)]
