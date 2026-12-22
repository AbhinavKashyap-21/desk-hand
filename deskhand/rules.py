"""The shop's rules in plain code.

The agent reads the policies and decides. This module does not trust that decision: it checks the
proposal against the records, once when it is made and again when a person approves it.
"""

import sqlite3
from datetime import date

from . import config, shop
from .models import PAYOUTS, Action, Proposal, Reason, Violation

RETURN_DAYS = 30
CREDIT_DAYS = 60
DAMAGE_DAYS = 14
WARRANTY_DAYS = 365
LOST_AFTER_DAYS = 7
LATE_DAYS = 3
MAX_RECENT_REFUNDS = 3


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def needs_manager(p: Proposal) -> bool:
    return (p.amount_cents or 0) > config.MANAGER_APPROVAL_OVER_CENTS


def is_lost(order: shop.Order, on: date) -> bool:
    return (
        order.status == "shipped"
        and order.last_scan_on is not None
        and (on - order.last_scan_on).days >= LOST_AFTER_DAYS
        and on > order.promised_by
    )


def check(conn: sqlite3.Connection, sender: str, on: date, p: Proposal) -> list[Violation]:
    """Return every rule the proposal breaks. An empty list means it may go to a reviewer.

    `on` is the day the ticket arrived, so a slow review never costs the customer their window.
    """
    found: list[Violation] = []

    def fail(code: str, message: str) -> None:
        found.append(Violation(code=code, message=message))

    if not p.reply.strip():
        fail("empty_reply", "The reply to the customer is empty.")

    if p.action not in PAYOUTS:
        if p.amount_cents:
            fail("unexpected_amount", f"{p.action} cannot carry an amount.")
        return found

    customer = shop.customer_by_email(conn, sender)
    order = shop.get_order(conn, p.order_id) if p.order_id else None
    # The same message for "missing" and "not yours", so nothing leaks about other customers.
    if customer is None or order is None or order.customer_id != customer["id"]:
        fail("order_not_found", f"Order {p.order_id} was not found for this customer.")
        return found

    if (
        p.action is not Action.CANCEL_ORDER
        and shop.recent_refunds(conn, customer["id"], on) >= MAX_RECENT_REFUNDS
    ):
        fail(
            "repeat_refunds",
            f"This customer had {MAX_RECENT_REFUNDS} or more refunds in 90 days. Escalate instead.",
        )

    # Whatever the reason, an order never pays back more than was paid for it.
    left = order.total_cents - order.paid_out_cents
    if order.paid_out_cents and (left <= 0 or (p.amount_cents or 0) > left):
        fail(
            "order_settled", f"Only {money(max(left, 0))} of order {order.id} is left to pay back."
        )

    if p.action is Action.CANCEL_ORDER:
        if order.status != "processing":
            fail(
                "not_cancellable",
                f"Order is {order.status}. Only unshipped orders can be cancelled.",
            )
        _check_amount(fail, p, order.total_cents - order.paid_out_cents)
        return found

    if p.reason is Reason.LATE_DELIVERY:
        _check_late(fail, p, order)
        return found

    if p.reason is Reason.LOST_IN_TRANSIT:
        _check_lost(fail, p, order, on)
        return found

    _check_delivered_items(fail, p, order, on)
    return found


def _check_amount(fail, p: Proposal, expected: int) -> None:
    if p.amount_cents != expected:
        given = "nothing" if p.amount_cents is None else money(p.amount_cents)
        fail("wrong_amount", f"Amount is {given} but the records give {money(expected)}.")


def _check_late(fail, p: Proposal, order: shop.Order) -> None:
    if p.action is not Action.REFUND:
        fail(
            "wrong_action", "A late delivery is only compensated with a refund of the shipping fee."
        )
    if order.delivered_on is None:
        fail("not_delivered", "The order has not been delivered.")
    elif (order.delivered_on - order.promised_by).days < LATE_DAYS:
        late = max(0, (order.delivered_on - order.promised_by).days)
        fail("not_late_enough", f"Delivered {late} days late. The rule needs {LATE_DAYS}.")
    if order.shipping_cents == 0 or order.shipping_refunded:
        fail("no_shipping_fee", "There is no shipping fee left to refund.")
    if p.items:
        fail("unexpected_items", "A shipping fee refund must not list items.")
    _check_amount(fail, p, order.shipping_cents)


def _check_lost(fail, p: Proposal, order: shop.Order, on: date) -> None:
    if not is_lost(order, on):
        fail(
            "not_lost",
            f"A parcel counts as lost after {LOST_AFTER_DAYS} days without a scan "
            "and once the promised date has passed.",
        )
    if order.paid_out_cents or any(x.paid_out for x in order.lines):
        fail("already_paid_out", "This order has already been refunded or replaced.")
    if p.action is Action.REFUND:
        _check_amount(fail, p, order.total_cents)
    elif p.action is Action.REPLACEMENT:
        wanted = {i.sku: i.quantity for i in p.items}
        if wanted != {x.sku: x.quantity for x in order.lines}:
            fail("wrong_items", "Replacing a lost parcel must cover every item in the order.")
        _check_stock(fail, p, order)
    else:
        fail("wrong_action", "A lost parcel is refunded or replaced, not credited.")


def _check_stock(fail, p: Proposal, order: shop.Order) -> None:
    if p.amount_cents:
        fail("unexpected_amount", "A replacement cannot carry an amount.")
    stock = {x.sku: x.stock for x in order.lines}
    for item in p.items:
        if stock.get(item.sku, 0) < item.quantity:
            fail("out_of_stock", f"{item.sku} is out of stock, so it cannot be replaced.")


def _check_delivered_items(fail, p: Proposal, order: shop.Order, on: date) -> None:
    if order.delivered_on is None:
        fail("not_delivered", "The order has not been delivered.")
        return
    if not p.items:
        fail("no_items", "List the items this covers.")
        return

    lines = {x.sku: x for x in order.lines}
    if len({i.sku for i in p.items}) != len(p.items):
        fail("duplicate_items", "List each item once.")
        return
    for item in p.items:
        line = lines.get(item.sku)
        if line is None:
            fail("wrong_items", f"{item.sku} is not in order {order.id}.")
            return
        if item.quantity < 1 or item.quantity > line.quantity:
            fail("wrong_quantity", f"The order has {line.quantity} of {item.sku}.")
        elif item.quantity > line.quantity - line.paid_out:
            fail("already_paid_out", f"{item.sku} has already been refunded, credited or replaced.")

    days = (on - order.delivered_on).days
    chosen = [lines[i.sku] for i in p.items]
    in_stock = all(lines[i.sku].stock >= i.quantity for i in p.items)

    if p.reason is Reason.CHANGE_OF_MIND:
        if any(x.final_sale for x in chosen):
            fail("final_sale", "Final sale items cannot be returned for a change of mind.")
        if p.action is Action.REFUND and days > RETURN_DAYS:
            fail(
                "window_closed", f"Delivered {days} days ago. Refunds end after {RETURN_DAYS} days."
            )
        elif p.action is Action.STORE_CREDIT and days > CREDIT_DAYS:
            fail(
                "window_closed", f"Delivered {days} days ago. Credit ends after {CREDIT_DAYS} days."
            )
        elif p.action is Action.REPLACEMENT:
            fail("wrong_action", "A change of mind is refunded or credited, not replaced.")
    elif p.reason in (Reason.DAMAGED_ON_ARRIVAL, Reason.WRONG_ITEM):
        if days > DAMAGE_DAYS:
            fail(
                "window_closed",
                f"Delivered {days} days ago. Arrival problems must be reported in {DAMAGE_DAYS} "
                "days. Escalate instead.",
            )
        if p.action is Action.STORE_CREDIT:
            fail("wrong_action", "An arrival problem is refunded or replaced, not credited.")
    elif p.reason is Reason.DEFECT:
        if days > WARRANTY_DAYS:
            fail(
                "window_closed", f"Delivered {days} days ago. The warranty is {WARRANTY_DAYS} days."
            )
        if p.action is Action.STORE_CREDIT or (p.action is Action.REFUND and in_stock):
            fail("wrong_action", "A defect is fixed with a replacement while the item is in stock.")
    else:
        fail("wrong_reason", f"{p.reason} is not a reason for {p.action}.")

    if p.action is Action.REPLACEMENT:
        _check_stock(fail, p, order)
    else:
        _check_amount(fail, p, sum(i.quantity * lines[i.sku].unit_cents for i in p.items))
