"""Sample data for Larkspur Outfitters. Every person, order and ticket here is made up.

Dates are written as "days before config.TODAY", which makes the policy edges easy to read:
delivered=30 is the last day of the refund window, delivered=31 is the first day after it.
"""

import json
import sqlite3
from datetime import timedelta
from pathlib import Path

from . import config, db

PRODUCTS = [
    ("TNT-2P", "Ridgeline 2-Person Tent", 249_00, 14),
    ("SLP-20", "Northfall Sleeping Bag", 189_00, 6),
    ("PCK-45", "Switchback 45L Pack", 164_00, 9),
    ("PCK-22", "Daybreak 22L Daypack", 79_00, 30),
    ("BTS-01", "Cairn Hiking Boots", 148_00, 12),
    ("JKT-RN", "Squall Rain Jacket", 129_00, 0),
    ("STV-01", "Ember Canister Stove", 54_00, 25),
    ("LMP-01", "Beacon Headlamp", 38_50, 40),
    ("BTL-01", "Trailhead Bottle 1L", 24_00, 80),
    ("FLC-01", "Hearth Fleece", 68_00, 22),
    ("GLV-01", "Timberline Gloves", 32_00, 18),
    ("MAT-01", "Cloudrest Sleeping Pad", 96_00, 0),
    ("SOK-03", "Merino Socks 3-Pack", 36_00, 60),
]

CUSTOMERS = [
    "Maya Torres", "Daniel Cho", "Priya Nair", "Owen Blake", "Grace Lin", "Samuel Ortiz",
    "Hannah Weiss", "Leo Martins", "Aisha Khan", "Tom Becker", "Rosa Delgado", "Victor Hale",
    "Nina Petrova", "Ethan Brooks", "Chloe Dubois", "Marcus Webb", "Yuki Tanaka", "Ben Foster",
    "Amara Obi", "Lucas Meyer", "Sofia Rossi", "James Carter", "Elena Popescu", "Noah Kim",
    "Zara Ahmed", "Peter Novak", "Ines Costa", "Ryan Walsh", "Olivia Grant",
]  # fmt: skip


def _order(
    id, customer, lines, *, placed, promised, shipped=None, delivered=None, scan=None, fee=8_00
):
    """`lines` holds (sku, quantity) or (sku, quantity, "final"). `promised` may be negative."""
    return dict(
        id=id, customer=customer, lines=lines, placed=placed, promised=promised,
        shipped=shipped, delivered=delivered, scan=scan, fee=fee,
    )  # fmt: skip


ORDERS = [
    _order("LO-1001", "Maya Torres", [("BTS-01", 1), ("SOK-03", 1)], placed=20, promised=14, shipped=18, delivered=15),
    _order("LO-1002", "Daniel Cho", [("PCK-45", 1)], placed=52, promised=45, shipped=50, delivered=45),
    _order("LO-1003", "Priya Nair", [("FLC-01", 1)], placed=88, promised=82, shipped=86, delivered=82),
    _order("LO-1004", "Owen Blake", [("LMP-01", 2)], placed=11, promised=5, shipped=9, delivered=5),
    _order("LO-1005", "Grace Lin", [("JKT-RN", 1)], placed=15, promised=9, shipped=13, delivered=9),
    _order("LO-1006", "Samuel Ortiz", [("STV-01", 1)], placed=146, promised=140, shipped=144, delivered=140),
    _order("LO-1007", "Hannah Weiss", [("TNT-2P", 1)], placed=17, promised=9, shipped=16, scan=11, fee=12_00),
    _order("LO-1008", "Leo Martins", [("SLP-20", 1), ("BTL-01", 2)], placed=13, promised=6, shipped=12, scan=8),
    _order("LO-1009", "Aisha Khan", [("PCK-22", 1)], placed=20, promised=13, shipped=18, delivered=7, fee=14_00),
    _order("LO-1010", "Tom Becker", [("TNT-2P", 1), ("MAT-01", 1)], placed=1, promised=-5, fee=0),
    _order("LO-1011", "Rosa Delgado", [("SLP-20", 1)], placed=4, promised=-2, shipped=3, scan=1),
    _order("LO-1012", "Victor Hale", [("BTL-01", 1)], placed=16, promised=10, shipped=14, delivered=10),
    _order("LO-1013", "Victor Hale", [("GLV-01", 1)], placed=36, promised=30, shipped=34, delivered=30),
    _order("LO-1014", "Victor Hale", [("FLC-01", 1)], placed=56, promised=50, shipped=54, delivered=50),
    _order("LO-1015", "Victor Hale", [("SOK-03", 2)], placed=76, promised=70, shipped=74, delivered=70),
    _order("LO-1016", "Nina Petrova", [("GLV-01", 1, "final")], placed=14, promised=8, shipped=12, delivered=8),
    _order("LO-1017", "Nina Petrova", [("BTS-01", 1, "final")], placed=10, promised=4, shipped=8, delivered=4),
    _order("LO-1018", "Ethan Brooks", [("PCK-45", 1)], placed=5, promised=-1, shipped=4, scan=1),
    _order("LO-1019", "Chloe Dubois", [("FLC-01", 1)], placed=18, promised=12, shipped=16, delivered=12),
    _order("LO-1020", "Chloe Dubois", [("FLC-01", 1), ("BTL-01", 1)], placed=17, promised=11, shipped=15, delivered=11),
    _order("LO-1021", "Marcus Webb", [("STV-01", 1)], placed=18, promised=12, shipped=16, delivered=12),
    _order("LO-1022", "Yuki Tanaka", [("PCK-22", 1)], placed=36, promised=30, shipped=34, delivered=30),
    _order("LO-1023", "Ben Foster", [("BTL-01", 2)], placed=37, promised=31, shipped=35, delivered=31),
    _order("LO-1024", "Amara Obi", [("FLC-01", 1)], placed=66, promised=60, shipped=64, delivered=60),
    _order("LO-1025", "Lucas Meyer", [("PCK-22", 1)], placed=67, promised=61, shipped=65, delivered=61),
    _order("LO-1026", "Sofia Rossi", [("MAT-01", 1)], placed=20, promised=14, shipped=18, delivered=14),
    _order("LO-1027", "James Carter", [("LMP-01", 1)], placed=28, promised=22, shipped=26, delivered=22),
    _order("LO-1028", "Elena Popescu", [("SOK-03", 1)], placed=16, promised=10, shipped=14, delivered=8),
    _order("LO-1029", "Noah Kim", [("TNT-2P", 1)], placed=9, promised=2, shipped=8, scan=5, fee=12_00),
    _order("LO-1030", "Zara Ahmed", [("BTL-01", 1), ("FLC-01", 1)], placed=26, promised=20, shipped=24, delivered=20),
    _order("LO-1031", "Peter Novak", [("BTS-01", 1)], placed=406, promised=400, shipped=404, delivered=400),
    _order("LO-1032", "Ines Costa", [("MAT-01", 1)], placed=206, promised=200, shipped=204, delivered=200),
    _order("LO-1033", "Ryan Walsh", [("STV-01", 1), ("LMP-01", 1)], placed=1, promised=-4),
    _order("LO-1034", "Ryan Walsh", [("BTS-01", 1)], placed=12, promised=6, shipped=10, delivered=6),
    _order("LO-1035", "Olivia Grant", [("PCK-45", 1)], placed=76, promised=70, shipped=74, delivered=70),
]  # fmt: skip

# (order, kind, reason, sku, quantity, amount, days ago)
PAST_PAYOUTS = [
    ("LO-1013", "refund", "change_of_mind", "GLV-01", 1, 32_00, 25),
    ("LO-1014", "refund", "damaged_on_arrival", "FLC-01", 1, 68_00, 45),
    ("LO-1015", "refund", "change_of_mind", "SOK-03", 2, 72_00, 66),
    ("LO-1030", "refund", "damaged_on_arrival", "BTL-01", 1, 24_00, 10),
]


def _day(days_ago: int | None) -> str | None:
    return None if days_ago is None else (config.TODAY - timedelta(days=days_ago)).isoformat()


def email_for(name: str) -> str:
    return name.lower().replace(" ", ".") + "@example.com"


def load_shop(conn: sqlite3.Connection) -> None:
    ids = {name: f"C{n:02d}" for n, name in enumerate(CUSTOMERS, 1)}
    prices = {sku: price for sku, _, price, _ in PRODUCTS}
    conn.execute("BEGIN")
    conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", PRODUCTS)
    conn.executemany(
        "INSERT INTO customers VALUES (?, ?, ?)", [(ids[n], n, email_for(n)) for n in CUSTOMERS]
    )
    for o in ORDERS:
        if o["delivered"] is not None:
            status, scan_day, scan = "delivered", o["delivered"], "Delivered"
        elif o["shipped"] is not None:
            status, scan_day, scan = "shipped", o["scan"], "Departed regional hub"
        else:
            status, scan_day, scan = "processing", None, None
        conn.execute(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                o["id"], ids[o["customer"]], status, _day(o["placed"]), _day(o["promised"]),
                _day(o["shipped"]), _day(o["delivered"]), _day(scan_day), scan, o["fee"],
            ),
        )  # fmt: skip
        for sku, quantity, *flags in o["lines"]:
            conn.execute(
                "INSERT INTO order_lines VALUES (?, ?, ?, ?, ?)",
                (o["id"], sku, quantity, prices[sku], int("final" in flags)),
            )
    conn.executemany(
        "INSERT INTO ledger (order_id, kind, reason, sku, quantity, amount_cents, created_on) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(*row[:6], _day(row[6])) for row in PAST_PAYOUTS],
    )
    conn.execute("COMMIT")


def load_cases() -> list[dict]:
    path = config.ROOT / "evals" / "tickets.jsonl"
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def add_ticket(conn: sqlite3.Connection, case: dict) -> None:
    conn.execute(
        "INSERT INTO tickets (id, sender, subject, body, received_on) VALUES (?, ?, ?, ?, ?)",
        (case["id"], case["from"], case["subject"], case["body"], config.TODAY.isoformat()),
    )


def fresh(path: Path | str = ":memory:") -> sqlite3.Connection:
    """A new shop with no tickets."""
    conn = db.create(path)
    load_shop(conn)
    return conn


def fresh_demo(path: Path | str) -> sqlite3.Connection:
    """The shop plus the tickets marked for the demo inbox."""
    conn = fresh(path)
    for case in load_cases():
        if case.get("inbox"):
            add_ticket(conn, case)
    return conn
