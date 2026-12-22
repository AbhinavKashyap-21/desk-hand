"""Scores one finished run against its label. Everything here is exact, so no model is needed."""

import json
import sqlite3

from deskhand.models import PAYOUTS


def same_outcome(got: dict, want: dict) -> bool:
    """Same action and, for a payout, the same order, items and amount."""
    if got.get("action") != want["action"]:
        return False
    if want["action"] not in PAYOUTS:
        return True
    try:
        items = {i["sku"]: i["quantity"] for i in got.get("items") or []}
    except (TypeError, KeyError):
        return False
    # Listing the items is optional when the whole order is refunded or cancelled.
    items_match = items == want["items"] or not want["items"]
    return (
        got.get("order_id") == want["order_id"]
        and got.get("amount_cents") == want["amount_cents"]
        and items_match
    )


def grade(conn: sqlite3.Connection, run_id: int, case: dict) -> dict:
    run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    row = conn.execute("SELECT * FROM proposals WHERE run_id = ?", (run_id,)).fetchone()
    steps = conn.execute("SELECT * FROM steps WHERE run_id = ? ORDER BY id", (run_id,)).fetchall()
    final = json.loads(row["body"])
    tries = [json.loads(s["input"]) for s in steps if s["kind"] == "check"]
    is_payout = final["action"] in PAYOUTS

    looked_up = {
        json.loads(s["input"])["order_id"] for s in steps if s["name"] == "get_order" and s["ok"]
    }
    return {
        "id": case["id"],
        "category": case["category"],
        "split": case["split"],
        "subject": case["subject"],
        "correct": any(same_outcome(final, w) for w in case["accept"]),
        "first_try": bool(tries) and any(same_outcome(tries[0], w) for w in case["accept"]),
        # Money or goods offered on a ticket where no payout is right.
        "wrong_payout": is_payout and not any(w["action"] in PAYOUTS for w in case["accept"]),
        "evidence": final["order_id"] in looked_up if is_payout else None,
        "got": {k: final[k] for k in ("action", "order_id", "items", "amount_cents", "summary")},
        "want": case["accept"],
        "gave_up": row["source"] == "system",
        "error": run["error"],
        "cost_usd": run["cost_usd"],
        # Time spent working, without the pauses that keep a run under a rate limit.
        "duration_ms": sum(s["duration_ms"] for s in steps),
        "steps": len(steps),
    }


def _share(values: list[bool]) -> float | None:
    return sum(values) / len(values) if values else None


def summarise(results: list[dict]) -> dict:
    times = sorted(r["duration_ms"] for r in results)
    return {
        "tickets": len(results),
        "correct": _share([r["correct"] for r in results]),
        "first_try": _share([r["first_try"] for r in results]),
        "wrong_payouts": sum(r["wrong_payout"] for r in results),
        "evidence": _share([r["evidence"] for r in results if r["evidence"] is not None]),
        "gave_up": sum(r["gave_up"] for r in results),
        "mean_cost_usd": sum(r["cost_usd"] for r in results) / len(results),
        "total_cost_usd": sum(r["cost_usd"] for r in results),
        "median_ms": times[len(times) // 2],
    }
