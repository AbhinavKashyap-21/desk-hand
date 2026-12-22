"""SQLite storage. Dates are ISO strings and money is integer cents."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE customers (id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE);
CREATE TABLE products (
  sku TEXT PRIMARY KEY, name TEXT NOT NULL, price_cents INTEGER NOT NULL,
  stock INTEGER NOT NULL CHECK (stock >= 0)
);
CREATE TABLE orders (
  id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES customers(id),
  status TEXT NOT NULL CHECK (status IN ('processing', 'shipped', 'delivered', 'cancelled')),
  placed_on TEXT NOT NULL, promised_by TEXT NOT NULL, shipped_on TEXT, delivered_on TEXT,
  last_scan_on TEXT, last_scan TEXT, shipping_cents INTEGER NOT NULL
);
CREATE TABLE order_lines (
  order_id TEXT NOT NULL REFERENCES orders(id), sku TEXT NOT NULL REFERENCES products(sku),
  quantity INTEGER NOT NULL, unit_cents INTEGER NOT NULL, final_sale INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (order_id, sku)
);
-- Every payout, in the order it happened. sku is NULL when the payout is not for an item.
CREATE TABLE ledger (
  id INTEGER PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(id),
  kind TEXT NOT NULL, reason TEXT NOT NULL, sku TEXT, quantity INTEGER,
  amount_cents INTEGER NOT NULL, created_on TEXT NOT NULL, proposal_id INTEGER
);
CREATE TABLE tickets (
  id TEXT PRIMARY KEY, sender TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
  received_on TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new'
);
CREATE TABLE runs (
  id INTEGER PRIMARY KEY, ticket_id TEXT NOT NULL REFERENCES tickets(id), agent TEXT NOT NULL,
  model TEXT, status TEXT NOT NULL, error TEXT, started_at TEXT NOT NULL,
  duration_ms INTEGER, cost_usd REAL NOT NULL DEFAULT 0, input_tokens INTEGER NOT NULL DEFAULT 0,
  output_tokens INTEGER NOT NULL DEFAULT 0, recorded INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE steps (
  id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id), kind TEXT NOT NULL,
  name TEXT NOT NULL, input TEXT, output TEXT, ok INTEGER NOT NULL DEFAULT 1,
  duration_ms INTEGER NOT NULL, input_tokens INTEGER NOT NULL DEFAULT 0,
  output_tokens INTEGER NOT NULL DEFAULT 0, cost_usd REAL NOT NULL DEFAULT 0
);
CREATE TABLE proposals (
  id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES runs(id),
  ticket_id TEXT NOT NULL REFERENCES tickets(id), body TEXT NOT NULL,
  source TEXT NOT NULL CHECK (source IN ('agent', 'system')),
  needs_manager INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE audit (
  id INTEGER PRIMARY KEY, ticket_id TEXT NOT NULL, proposal_id INTEGER, actor TEXT NOT NULL,
  event TEXT NOT NULL, detail TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def connect(path: Path | str) -> sqlite3.Connection:
    # Autocommit: code that needs several writes to succeed together opens its own transaction.
    conn = sqlite3.connect(path, isolation_level=None, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create(path: Path | str) -> sqlite3.Connection:
    """Create an empty database with the schema."""
    conn = connect(path)
    conn.executescript(SCHEMA)
    return conn


def upgrade(conn: sqlite3.Connection) -> None:
    """Add what a database from an earlier version lacks."""
    if "recorded" not in {c["name"] for c in conn.execute("PRAGMA table_info(runs)")}:
        conn.execute("ALTER TABLE runs ADD COLUMN recorded INTEGER NOT NULL DEFAULT 0")
