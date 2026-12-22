import json

import pytest

from deskhand import config, seed
from deskhand.agents.baseline import BaselineAgent
from evals import run as evaluation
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


def test_a_stopped_evaluation_resumes(monkeypatch, tmp_path, capsys):
    """The model's limit is hit on the third ticket. The second attempt only does what is left."""
    worked = []

    class Limited(BaselineAgent):
        limit = 2

        def work(self, ticket, tools, recorder):
            if len(worked) >= self.limit:
                raise RuntimeError("limit")
            worked.append(ticket["id"])
            return super().work(ticket, tools, recorder)

    agent = Limited()
    cases = seed.load_cases()[:4]
    monkeypatch.setattr(seed, "load_cases", lambda: cases)
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(evaluation.agents, "make", lambda name: agent)
    command = ["run", "--agent", "baseline", "--workers", "1"]

    monkeypatch.setattr("sys.argv", command)
    assert evaluation.main() == 1
    assert "Stopped at 2 of 4" in capsys.readouterr().err
    agent.limit = 99
    monkeypatch.setattr("sys.argv", [*command, "--resume"])
    assert evaluation.main() == 0
    assert worked == ["T-01", "T-02", "T-03", "T-04"]
    [saved] = tmp_path.iterdir()
    assert len(json.loads(saved.read_text(encoding="utf-8"))["results"]) == 4
