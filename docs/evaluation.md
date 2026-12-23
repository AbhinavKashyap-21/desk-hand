# Evaluation

There are 50 tickets with known right answers, 20 of them held out from prompt tuning. A result is correct only if the action, order, items and amount all match. Each ticket runs against its own fresh copy of the shop.

```bash
uv run python -m evals.run --agent baseline
uv run python -m evals.run --agent gemini
uv run python -m evals.run --agent claude
```

A run stops starting new tickets once it has spent `--budget` dollars, which is 10 by default. If a rate limit or an error stops it part way, the finished tickets are kept. Run the same command with `--resume` to do the rest.

**Gemini's free tier.** The default is `gemini-3.5-flash-lite`, because free limits on the larger Flash models can be too low for 50 tickets. Requests are spaced to 12 a minute (`DESKHAND_GEMINI_RPM`), so a full run should take roughly 20 to 25 minutes. Your project's real limits are on [this page](https://aistudio.google.com/rate-limit). Costs are shown at the paid price, even when the free tier charges nothing.

| Agent | Correct | Held out | Right first try | Wrong payouts |
|---|---|---|---|---|
| Keyword baseline | 62% | 60% | 32% | 3 |
| Gemini 3.5 Flash-Lite | 96% | 95% | 94% | 0 |
| Claude Opus 5.6 | not run yet | | | |

Each score is from one run, on 22 December 2026. The Gemini run cost about $0.22 at the paid price. Google's servers were overloaded twice, so it was resumed for the tickets that were left, and no finished ticket was run again.

**Gemini's two misses.** Both were on the safe side for money, but the second one matters:

- T-11 asks for a refund that was already paid. The right answer is to say so. Gemini did not use the earlier refund and sent the ticket to a specialist.
- T-37 threatens small claims court, which always goes to a specialist. Gemini judged only the return window and drafted a refusal.

A wrong payout is money or goods offered on a ticket where the right answer gives none. All three of the baseline's passed the rule check. For example, the baseline refunded a stove that had burned the customer, which should have gone to a specialist. This is why the rule check does not replace the reviewer.

**The first version of this test set was too easy.** The baseline scored 90% on it, because the tickets used the same words its keywords looked for. I reworded 18 tickets to sound like real customers and kept every right answer the same. The baseline then dropped to 62%.
