import pytest

from deskhand.agents.baseline import BaselineAgent
from evals.graders import same_outcome, summarise
from evals.run import run_case

WANT = {"action": "refund", "order_id": "LO-1", "amount_cents": 500, "items": {"A": 1}}
GOT = {
    "action": "refund",
    "order_id": "LO-1",
    "amount_cents": 500,
    "items": [{"sku": "A", "quantity": 1}],
}


@pytest.mark.parametrize(
    ("change", "same"),
    [
        ({}, True),
        ({"action": "store_credit"}, False),
        ({"order_id": "LO-2"}, False),
        ({"amount_cents": 501}, False),
        ({"items": []}, False),
        ({"items": ["A"]}, False),
    ],
)
def test_same_outcome(change, same):
    assert same_outcome({**GOT, **change}, WANT) is same


def test_words_only_outcomes_ignore_the_other_fields():
    assert same_outcome({"action": "reply_only", "order_id": "LO-1"}, {"action": "reply_only"})


def test_a_payout_on_a_no_payout_ticket_is_flagged(cases):
    """T-01 is a valid refund. Relabelled as 'no payout', the same run must be flagged."""
    case = next(c for c in cases if c["id"] == "T-01")
    assert not run_case(BaselineAgent(), case)["wrong_payout"]
    flipped = {**case, "accept": [{"action": "reply_only"}]}
    result = run_case(BaselineAgent(), flipped)
    assert result["wrong_payout"] and not result["correct"]


def test_summary(cases):
    results = [run_case(BaselineAgent(), c) for c in cases[:5]]
    s = summarise(results)
    assert s["tickets"] == 5
    assert s["correct"] == sum(r["correct"] for r in results) / 5
