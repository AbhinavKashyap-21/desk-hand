"""A baseline with no model: keywords pick the reason and simple rules pick the action.

It shows what the evaluation score looks like without AI, and lets the demo run without an API key.
"""

import re

from .. import config
from ..recorder import Recorder
from ..rules import money
from ..tools import PROPOSE, Toolbox

# The first match wins, so the order matters.
KEYWORDS = [
    ("cancellation", r"\bcancel\b"),
    ("late_delivery", r"\blate\b|days after|later than"),
    ("lost_in_transit", r"never arrived|tracking|turned up|missing|where is|when .* arrive"),
    ("damaged_on_arrival", r"arrived with|on arrival|cracked|smashed|torn|came with|dented|leaked"),
    ("wrong_item", r"wrong (size|item|boots)|not the .* i ordered"),
    ("defect", r"stopped|broke|dead|failed|won't|split"),
    ("change_of_mind", r"\breturn\b|send back|refund|money back"),
]
SPECIALIST = r"lawyer|legal|sue\b|burn|injur|hospital|urgent care"


class BaselineAgent:
    name = "baseline"
    model = None

    def work(self, ticket, tools: Toolbox, recorder: Recorder) -> str | None:
        text = f"{ticket['subject']} {ticket['body']}".lower()
        customer, _ = tools.call("find_customer", {})
        first_name = customer["name"].split()[0] if customer["found"] else "there"

        def submit(action, reason, order_id=None, items=(), amount=None, reply="") -> dict:
            result, _ = tools.call(
                PROPOSE,
                {
                    "action": action,
                    "reason": reason,
                    "order_id": order_id,
                    "items": [{"sku": x["sku"], "quantity": x["quantity"]} for x in items],
                    "amount_cents": amount,
                    "policy_ids": [],
                    "summary": f"Keywords matched '{reason.replace('_', ' ')}'.",
                    "reply": f"Hi {first_name},\n\n{reply}\n\nLarkspur Outfitters",
                },
            )
            return result

        def escalate() -> None:
            submit("escalate", "needs_specialist", reply="A specialist will reply soon.")

        def decline() -> None:
            submit("reply_only", "not_eligible", reply="We can't do this under our policy.")

        if re.search(SPECIALIST, text):
            return escalate()
        reason = next((r for r, pattern in KEYWORDS if re.search(pattern, text)), None)
        orders = tools.call("list_orders", {})[0]["orders"]
        if reason is None or not orders:
            submit("reply_only", "information", reply="Could you tell us more about your order?")
            return None

        mentioned = re.search(r"lo-\d{4}", text)
        order_id = mentioned[0].upper() if mentioned else orders[0]["order_id"]
        order, found = tools.call("get_order", {"order_id": order_id})
        if not found:
            return decline()

        named = [x for x in order["items"] if any(w in text for w in _names(x["name"]))]
        items = named or order["items"]
        value = sum(x["unit_price_cents"] * x["quantity"] for x in items)
        wants_refund = bool(re.search(r"refund|money back", text))

        # Options to try in order. The rule check rejects the ones that do not apply.
        refund = ("refund", items, value)
        replace = ("replacement", items, None)
        if reason == "cancellation":
            options = [("cancel_order", [], order["total_cents"])]
        elif reason == "late_delivery":
            options = [("refund", [], order["shipping_fee_cents"])]
        elif reason == "lost_in_transit":
            whole = ("refund", [], order["total_cents"])
            options = [whole] if wants_refund else [("replacement", order["items"], None), whole]
        elif reason == "change_of_mind":
            options = [refund, ("store_credit", items, value)]
        elif reason == "defect":
            options = [replace, refund]
        else:
            options = [refund, replace] if wants_refund else [replace, refund]

        for action, chosen, amount in options[: config.MAX_FAILED_PROPOSALS - 1]:
            sum_text = f" for {money(amount)}" if amount else ""
            reply = f"We're arranging a {action.replace('_', ' ')}{sum_text} on order {order_id}."
            result = submit(action, reason, order_id, chosen, amount, reply)
            if result["accepted"]:
                return None
            if any("Escalate" in p for p in result["problems"]):
                return escalate()
        return decline()


def _names(product: str) -> list[str]:
    """Words a customer might use for a product: 'Merino Socks 3-Pack' gives 'socks', 'merino'."""
    return [w for w in re.findall(r"[a-z]{4,}", product.lower()) if w not in ("pack", "sleeping")]
