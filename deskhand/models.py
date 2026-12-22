"""The shapes that pass between the agent, the rules and the API."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Action(StrEnum):
    REFUND = "refund"
    STORE_CREDIT = "store_credit"
    REPLACEMENT = "replacement"
    CANCEL_ORDER = "cancel_order"
    REPLY_ONLY = "reply_only"
    ESCALATE = "escalate"


# Actions that give the customer money or goods.
PAYOUTS = {Action.REFUND, Action.STORE_CREDIT, Action.REPLACEMENT, Action.CANCEL_ORDER}


class Reason(StrEnum):
    CHANGE_OF_MIND = "change_of_mind"
    DAMAGED_ON_ARRIVAL = "damaged_on_arrival"
    WRONG_ITEM = "wrong_item"
    DEFECT = "defect"
    LOST_IN_TRANSIT = "lost_in_transit"
    LATE_DELIVERY = "late_delivery"
    CANCELLATION = "cancellation"
    INFORMATION = "information"
    NOT_ELIGIBLE = "not_eligible"
    NEEDS_SPECIALIST = "needs_specialist"


class ItemRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: str
    quantity: int


class Proposal(BaseModel):
    """One action for a person to approve. Amounts are in cents to avoid rounding errors."""

    model_config = ConfigDict(extra="forbid")

    action: Action
    reason: Reason
    order_id: str | None = Field(description="The order this is about, or null if none")
    items: list[ItemRef] = Field(
        description="Items covered. Empty for a late-delivery refund, cancellation, "
        "reply_only and escalate."
    )
    amount_cents: int | None = Field(
        description="Exact amount in cents for refund, store_credit and cancel_order. "
        "Null otherwise."
    )
    policy_ids: list[str] = Field(description="Ids of the policy sections relied on")
    summary: str = Field(
        description="One or two sentences telling the reviewer why this is the right action"
    )
    reply: str = Field(description="Draft reply to the customer")


class Violation(BaseModel):
    code: str
    message: str
