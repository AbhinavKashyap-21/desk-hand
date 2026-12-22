"""The tools an agent can call. Five read records and one submits a proposal for review.

A toolbox belongs to one ticket. The sender's address comes from the ticket and is never a tool
argument, so no wording in a message can make a tool look at another customer's orders.
"""

import sqlite3
import time
from datetime import date

from pydantic import ValidationError

from . import policies, rules, shop
from .models import Proposal
from .recorder import Recorder

_ORDER_ID = {
    "type": "object",
    "properties": {"order_id": {"type": "string", "description": "For example LO-1001"}},
    "required": ["order_id"],
    "additionalProperties": False,
}
_NOTHING = {"type": "object", "properties": {}, "required": [], "additionalProperties": False}

READ_TOOLS = [
    {
        "name": "find_customer",
        "description": "Look up the customer who sent this ticket, by the address it came from. "
        "Also returns how many refunds they had in the last 90 days.",
        "input_schema": _NOTHING,
    },
    {
        "name": "list_orders",
        "description": "List all orders placed by the customer who sent this ticket, newest first.",
        "input_schema": _NOTHING,
    },
    {
        "name": "get_order",
        "description": "Get one order in full: status, dates, days since delivery, items with unit "
        "prices, stock and final sale flags, the shipping fee, and what was already paid out.",
        "input_schema": _ORDER_ID,
    },
    {
        "name": "track_shipment",
        "description": "Get the carrier's last scan and the promised delivery date for one order.",
        "input_schema": _ORDER_ID,
    },
    {
        "name": "search_policies",
        "description": "Search the shop's policies. Returns the best matching sections with their "
        "ids. Search again with other words if the answer is not there.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
    },
]

PROPOSE = "propose_action"
PROPOSE_DESCRIPTION = (
    "Submit the one action you recommend, for a person to approve. This ends your work on the "
    "ticket. If it breaks a shop rule it is returned with the reason, and you can submit a "
    "corrected one."
)


class Toolbox:
    def __init__(self, conn: sqlite3.Connection, ticket: sqlite3.Row, recorder: Recorder):
        self.conn = conn
        self.sender: str = ticket["sender"]
        self.on = date.fromisoformat(ticket["received_on"])
        self.recorder = recorder
        self.accepted: Proposal | None = None
        self.failed_proposals = 0

    def call(self, name: str, args: dict) -> tuple[dict, bool]:
        """Run a tool. Returns its result, and whether it worked."""
        started = time.perf_counter()
        handler = {
            "find_customer": self._find_customer,
            "list_orders": self._list_orders,
            "get_order": self._get_order,
            "track_shipment": self._track_shipment,
            "search_policies": self._search_policies,
            PROPOSE: self._propose,
        }.get(name)
        if handler is None:
            result = {"error": f"There is no tool called {name}."}
        else:
            try:
                result = handler(**args)
            except TypeError:
                result = {"error": f"Wrong arguments for {name}."}
        ok = "error" not in result and result.get("accepted", True)
        kind = "check" if name == PROPOSE else "tool"
        self.recorder.step(kind, name, started=started, input=args, output=result, ok=ok)
        return result, ok

    def _customer(self) -> sqlite3.Row | None:
        return shop.customer_by_email(self.conn, self.sender)

    def _owned(self, order_id: str) -> shop.Order | None:
        customer, order = self._customer(), shop.get_order(self.conn, order_id)
        return order if customer and order and order.customer_id == customer["id"] else None

    def _find_customer(self) -> dict:
        customer = self._customer()
        if customer is None:
            return {"found": False, "note": "No customer uses the address this ticket came from."}
        return {
            "found": True,
            "name": customer["name"],
            "refunds_in_last_90_days": shop.recent_refunds(self.conn, customer["id"], self.on),
        }

    def _list_orders(self) -> dict:
        customer = self._customer()
        orders = shop.orders_for(self.conn, customer["id"]) if customer else []
        return {
            "orders": [
                {
                    "order_id": o.id,
                    "status": o.status,
                    "placed_on": o.placed_on,
                    "items": [f"{x.quantity} x {x.name}" for x in o.lines],
                    "total_cents": o.total_cents,
                }
                for o in orders
            ]
        }

    def _get_order(self, order_id: str) -> dict:
        o = self._owned(order_id)
        if o is None:
            return {"error": f"Order {order_id} was not found for this customer."}
        return {
            "order_id": o.id,
            "status": o.status,
            "placed_on": o.placed_on,
            "promised_by": o.promised_by,
            "delivered_on": o.delivered_on,
            "days_since_delivery": (self.on - o.delivered_on).days if o.delivered_on else None,
            "items": [
                {
                    "sku": x.sku,
                    "name": x.name,
                    "quantity": x.quantity,
                    "unit_price_cents": x.unit_cents,
                    "final_sale": x.final_sale,
                    "quantity_already_paid_out": x.paid_out,
                    "stock": x.stock,
                }
                for x in o.lines
            ],
            "shipping_fee_cents": o.shipping_cents,
            "total_cents": o.total_cents,
            "already_paid_out_cents": o.paid_out_cents,
        }

    def _track_shipment(self, order_id: str) -> dict:
        o = self._owned(order_id)
        if o is None:
            return {"error": f"Order {order_id} was not found for this customer."}
        if o.shipped_on is None:
            return {"status": o.status, "note": "Not shipped yet.", "promised_by": o.promised_by}
        return {
            "status": o.status,
            "promised_by": o.promised_by,
            "days_past_promise": max(0, ((o.delivered_on or self.on) - o.promised_by).days),
            "last_scan": o.last_scan,
            "last_scan_on": o.last_scan_on,
            "days_since_last_scan": (self.on - o.last_scan_on).days,
        }

    def _search_policies(self, query: str) -> dict:
        return {"sections": [s._asdict() for s in policies.search(query)]}

    def _propose(self, **args) -> dict:
        try:
            proposal = Proposal.model_validate(args)
        except ValidationError as e:
            problems = [f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()]
            self.failed_proposals += 1
            return {"accepted": False, "problems": problems}
        found = rules.check(self.conn, self.sender, self.on, proposal)
        if found:
            self.failed_proposals += 1
            return {"accepted": False, "problems": [v.message for v in found]}
        self.accepted = proposal
        return {"accepted": True}
