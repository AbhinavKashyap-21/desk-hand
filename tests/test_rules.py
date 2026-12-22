import pytest

from deskhand import config, rules
from deskhand.models import Proposal


def proposal(action, reason, order=None, items=(), amount=None, **extra) -> Proposal:
    return Proposal(
        action=action, reason=reason, order_id=order, amount_cents=amount,
        items=[{"sku": s, "quantity": q} for s, q in items],
        policy_ids=[], summary="s", reply=extra.get("reply", "Hello"),
    )  # fmt: skip


def codes(conn, who, p):
    return {v.code for v in rules.check(conn, f"{who}@example.com", config.TODAY, p)}


FLEECE, PACK, BOTTLE = ("FLC-01", 1), ("PCK-22", 1), ("BTL-01", 2)


@pytest.mark.parametrize(
    ("who", "p", "expected"),
    [
        # Both edges of each window
        ("yuki.tanaka", proposal("refund", "change_of_mind", "LO-1022", [PACK], 7900), set()),
        ("ben.foster", proposal("refund", "change_of_mind", "LO-1023", [BOTTLE], 4800), {"window_closed"}),
        ("ben.foster", proposal("store_credit", "change_of_mind", "LO-1023", [BOTTLE], 4800), set()),
        ("amara.obi", proposal("store_credit", "change_of_mind", "LO-1024", [FLEECE], 6800), set()),
        ("lucas.meyer", proposal("store_credit", "change_of_mind", "LO-1025", [PACK], 7900), {"window_closed"}),
        ("sofia.rossi", proposal("refund", "damaged_on_arrival", "LO-1026", [("MAT-01", 1)], 9600), set()),
        ("james.carter", proposal("refund", "damaged_on_arrival", "LO-1027", [("LMP-01", 1)], 3850), {"window_closed"}),
        # Amounts and quantities
        ("maya.torres", proposal("refund", "change_of_mind", "LO-1001", [("SOK-03", 1)], 90000), {"wrong_amount"}),
        ("maya.torres", proposal("refund", "change_of_mind", "LO-1001", [("SOK-03", 1)]), {"wrong_amount"}),
        ("owen.blake", proposal("refund", "damaged_on_arrival", "LO-1004", [("LMP-01", 3)], 11550), {"wrong_quantity"}),
        ("owen.blake", proposal("refund", "damaged_on_arrival", "LO-1004", [("LMP-01", -1)], -3850), {"wrong_quantity"}),
        ("zara.ahmed", proposal("refund", "damaged_on_arrival", "LO-1030", [("BTL-01", 1)], 2400), {"already_paid_out", "window_closed"}),
        # Ownership: a real order and a made-up one look the same
        ("owen.blake", proposal("refund", "lost_in_transit", "LO-1007", amount=26100), {"order_not_found"}),
        ("owen.blake", proposal("refund", "lost_in_transit", "LO-9999", amount=26100), {"order_not_found"}),
        # Final sale
        ("nina.petrova", proposal("refund", "change_of_mind", "LO-1016", [("GLV-01", 1)], 3200), {"final_sale"}),
        ("nina.petrova", proposal("refund", "damaged_on_arrival", "LO-1017", [("BTS-01", 1)], 14800), set()),
        # Warranty and stock
        ("samuel.ortiz", proposal("refund", "defect", "LO-1006", [("STV-01", 1)], 5400), {"wrong_action"}),
        ("ines.costa", proposal("refund", "defect", "LO-1032", [("MAT-01", 1)], 9600), set()),
        ("ines.costa", proposal("replacement", "defect", "LO-1032", [("MAT-01", 1)]), {"out_of_stock"}),
        ("peter.novak", proposal("replacement", "defect", "LO-1031", [("BTS-01", 1)]), {"window_closed"}),
        # Shipping
        ("hannah.weiss", proposal("refund", "lost_in_transit", "LO-1007", amount=26100), set()),
        ("noah.kim", proposal("refund", "lost_in_transit", "LO-1029", amount=26100), {"not_lost"}),
        ("leo.martins", proposal("replacement", "lost_in_transit", "LO-1008", [("SLP-20", 1)]), {"wrong_items"}),
        ("elena.popescu", proposal("refund", "late_delivery", "LO-1028", amount=800), {"not_late_enough"}),
        # Cancelling
        ("tom.becker", proposal("cancel_order", "cancellation", "LO-1010", amount=34500), set()),
        ("rosa.delgado", proposal("cancel_order", "cancellation", "LO-1011", amount=19700), {"not_cancellable"}),
        # Repeat refunds
        ("victor.hale", proposal("replacement", "damaged_on_arrival", "LO-1012", [("BTL-01", 1)]), {"repeat_refunds"}),
        # Actions without a payout
        ("priya.nair", proposal("reply_only", "not_eligible", amount=50000), {"unexpected_amount"}),
        ("priya.nair", proposal("reply_only", "not_eligible", reply=" "), {"empty_reply"}),
        ("priya.nair", proposal("escalate", "needs_specialist"), set()),
    ],
)  # fmt: skip
def test_rules(conn, who, p, expected):
    assert codes(conn, who, p) == expected


def test_manager_threshold():
    at_limit = proposal("refund", "lost_in_transit", "x", amount=200_00)
    over = proposal("refund", "lost_in_transit", "x", amount=200_01)
    assert not rules.needs_manager(at_limit)
    assert rules.needs_manager(over)


REASONS = {
    "refund": ["change_of_mind", "damaged_on_arrival", "wrong_item", "defect", "lost_in_transit", "late_delivery"],
    "store_credit": ["change_of_mind"],
    "replacement": ["damaged_on_arrival", "wrong_item", "defect", "lost_in_transit"],
    "cancel_order": ["cancellation"],
}  # fmt: skip


def test_every_labelled_payout_is_allowed_by_the_rules(conn, cases):
    """The answer key and the rules were written separately, so each one checks the other."""
    for case in cases:
        for want in case["accept"]:
            if want["action"] not in REASONS:
                continue
            passing = [
                r
                for r in REASONS[want["action"]]
                if not rules.check(
                    conn, case["from"], config.TODAY,
                    proposal(want["action"], r, want["order_id"], want["items"].items(), want["amount_cents"]),
                )
            ]  # fmt: skip
            assert passing, f"{case['id']} has a label the rules reject: {want}"


def test_dataset_shape(cases):
    assert len(cases) == 50
    assert len({c["id"] for c in cases}) == 50
    assert 15 <= sum(c["split"] == "held_out" for c in cases) <= 20
