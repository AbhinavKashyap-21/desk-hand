# Deskhand

An AI agent that handles support tickets for a made-up outdoor shop. It reads a ticket, looks up the order and the policies, and proposes one action, such as a refund. Code checks the proposal against the shop's rules, and nothing happens until a person approves it.

![A ticket with the proposed refund, the draft reply and the run steps](docs/review.png)

## Try it

You need [uv](https://docs.astral.sh/uv/) and Node 22 or later.

```bash
cd web && npm ci && npm run build && cd ..
uv run uvicorn deskhand.api:app
```

Open http://localhost:8000. The keyword baseline works straight away. To use Claude, sign in once and restart the server. Usage is billed to your Claude Console account.

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

With Docker, copy `.env.example` to `.env` and put an API key in it:

```bash
docker build -t deskhand .
docker run -p 8000:8000 --env-file .env deskhand
```

To reset the sample data, stop the server and delete `deskhand.db`.

## How it works

```
ticket -> agent loop <-> five read-only tools (customer, orders, tracking, policies)
              |  ^
     proposal |  | sent back with the reason
              v  |
          rule check -> person approves -> rules checked again -> action runs once
```

| Part | File |
|---|---|
| Agent loop, prompt and limits | `deskhand/agents/claude.py` |
| Tools, scoped to the ticket's sender | `deskhand/tools.py` |
| Shop rules in plain code | `deskhand/rules.py` |
| Approval and the only code that changes an order | `deskhand/approvals.py` |
| Steps, tokens, time and cost of each run | `deskhand/recorder.py` |
| Labelled tickets and graders | `evals/` |
| Review screen | `web/src/` |

## Design decisions

**The model never holds a dangerous tool.** Its only way to act is `propose_action`, which writes a row for a person to review. A ticket that says "ignore your rules" has nothing to unlock.

**Identity is not a tool argument.** The sender's address comes from the ticket, so no wording can make a lookup return someone else's order. An order that belongs to another customer and an order that does not exist give the same answer.

**Rules run twice.** Once when the agent proposes, so it can correct itself, and once at approval, because the order may have changed. Approval is a single database transaction, so ten clicks pay out once. A test does exactly that.

**Every dead end reaches a person.** API errors, refusals, step limits and cost limits all turn into an escalation with the reason.

**No agent framework.** The loop is about 50 lines, and its limits and records are the point of the project.

## Evaluation

There are 50 tickets with known right answers, 20 of them held out from prompt tuning. A result is correct only if the action, order, items and amount all match. Each ticket runs against its own fresh copy of the shop.

```bash
uv run python -m evals.run --agent baseline
uv run python -m evals.run --agent claude
```

The Claude run is billed to your account. It stops starting new tickets once it has spent `--budget` dollars, which is 10 by default.

| Agent | Correct | Held out | Right first try | Wrong payouts |
|---|---|---|---|---|
| Keyword baseline | 62% | 60% | 32% | 3 |
| Claude | not run yet | | | |

A wrong payout is money or goods offered on a ticket where the right answer gives none. All three passed the rule check. For example, the baseline refunded a stove that had burned the customer, which should have gone to a specialist. This is why the rule check does not replace the reviewer.

**The first version of this test set was too easy.** The baseline scored 90% on it, because the tickets used the same words its keywords looked for. I reworded 18 tickets to sound like real customers and kept every right answer the same. The baseline then dropped to 62%.

## Limits

- The people, orders and tickets are made up, and one author wrote both the tickets and the rules.
- There are no logins. The reviewer states whether they are a manager, which a real deployment must take from the signed-in user.
- One ticket gets one action. A ticket with two unrelated problems needs a person.
- The graders check the decision, not how well the reply is written.
- Claude Opus 5.6 needs 30-day data retention on your Anthropic organization. Set `DESKHAND_MODEL` to use another model.
- The sample shop is frozen on 15 December 2026 so that return windows do not drift.

## Tests

```bash
uv run pytest
uv run ruff check .
```

The tests use the real Anthropic SDK with a scripted network layer, so they need no key.
