"""Read the shop's records."""

import sqlite3
from dataclasses import dataclass, field
from datetime import date, timedelta


@dataclass(frozen=True)
class Line:
    sku: str
    name: str
    quantity: int
    unit_cents: int
    final_sale: bool
    paid_out: int  # units already refunded, credited or replaced
    stock: int


@dataclass(frozen=True)
class Order:
    id: str
    customer_id: str
    status: str
    placed_on: date
    promised_by: date
    shipped_on: date | None
    delivered_on: date | None
    last_scan_on: date | None
    last_scan: str | None
    shipping_cents: int
    paid_out_cents: int
    shipping_refunded: bool
    lines: list[Line] = field(default_factory=list)

    @property
    def total_cents(self) -> int:
        return self.shipping_cents + sum(x.quantity * x.unit_cents for x in self.lines)


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def customer_by_email(conn: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM customers WHERE lower(email) = lower(?)", (email.strip(),)
    ).fetchone()


def orders_for(conn: sqlite3.Connection, customer_id: str) -> list[Order]:
    rows = conn.execute(
        "SELECT id FROM orders WHERE customer_id = ? ORDER BY placed_on DESC, id DESC",
        (customer_id,),
    )
    return [get_order(conn, r["id"]) for r in rows]


def get_order(conn: sqlite3.Connection, order_id: str) -> Order | None:
    o = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if o is None:
        return None
    paid = conn.execute(
        "SELECT sku, reason, quantity, amount_cents FROM ledger WHERE order_id = ?", (order_id,)
    ).fetchall()
    lines = [
        Line(
            sku=r["sku"],
            name=r["name"],
            quantity=r["quantity"],
            unit_cents=r["unit_cents"],
            final_sale=bool(r["final_sale"]),
            paid_out=sum(p["quantity"] or 0 for p in paid if p["sku"] == r["sku"]),
            stock=r["stock"],
        )
        for r in conn.execute(
            "SELECT l.*, p.name, p.stock FROM order_lines l JOIN products p USING (sku) "
            "WHERE order_id = ? ORDER BY l.sku",
            (order_id,),
        )
    ]
    return Order(
        id=o["id"],
        customer_id=o["customer_id"],
        status=o["status"],
        placed_on=date.fromisoformat(o["placed_on"]),
        promised_by=date.fromisoformat(o["promised_by"]),
        shipped_on=_date(o["shipped_on"]),
        delivered_on=_date(o["delivered_on"]),
        last_scan_on=_date(o["last_scan_on"]),
        last_scan=o["last_scan"],
        shipping_cents=o["shipping_cents"],
        paid_out_cents=sum(p["amount_cents"] for p in paid),
        shipping_refunded=any(p["reason"] == "late_delivery" for p in paid),
        lines=lines,
    )


def recent_refunds(conn: sqlite3.Connection, customer_id: str, on: date, days: int = 90) -> int:
    """How many separate refunds the customer received in the last `days` days."""
    since = (on - timedelta(days=days)).isoformat()
    return conn.execute(
        "SELECT count(DISTINCT l.order_id || l.created_on) FROM ledger l "
        "JOIN orders o ON o.id = l.order_id "
        "WHERE o.customer_id = ? AND l.kind = 'refund' AND l.created_on >= ?",
        (customer_id, since),
    ).fetchone()[0]
