# Deskhand

An AI agent that handles support tickets for a made-up outdoor shop. It reads a ticket, looks up the order and the policies, and proposes one action, such as a refund. Code checks the proposal against the shop's rules, and nothing happens until a person approves it.

![A ticket with the proposed refund, the draft reply and the run steps](docs/review.png)

## Try it

You need [uv](https://docs.astral.sh/uv/) and Node 22 or later.

```bash
cd web && npm ci && npm run build && cd ..
uv run uvicorn deskhand.api:app
```

In Windows PowerShell:

```powershell
cd web; npm.cmd ci; npm.cmd run build; cd ..
uv run uvicorn deskhand.api:app
```

Open http://localhost:8000. The keyword baseline works straight away. A model needs one of the setups below.

### Gemini

1. Create a key in [Google AI Studio](https://aistudio.google.com/app/api-keys).
2. Copy `.env.example` to `.env` (`Copy-Item .env.example .env` in PowerShell), remove the `# ` in front of `GEMINI_API_KEY=` and paste the key after it. Git ignores `.env`.
3. Restart the server. It reads `.env` by itself.

Google uses free-tier content to improve its products. The sample tickets are made up, so nothing private is sent.

### Claude

Sign in once and restart the server. Usage is billed to your Claude Console account.

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

### Docker

Put an API key in `.env` as above, then:

```bash
docker build -t deskhand .
docker run -p 8000:8000 --env-file .env -e DESKHAND_PUBLIC=0 deskhand
```

Without `DESKHAND_PUBLIC=0`, the image runs as a public copy.

To reset the sample data, stop the server and delete `deskhand.db`.

## Put it online

A public copy (`DESKHAND_PUBLIC=1`, the default in the Docker image) is safe to share:

- Each visitor gets a private copy of the shop, kept by a cookie. What one person writes or approves is never shown to another.
- Live model runs are limited to 3 a day for each visitor (`DESKHAND_LIVE_RUNS_PER_VISITOR`) and 30 a day in total (`DESKHAND_LIVE_RUNS_PER_DAY`). At most four happen at once.
- When live runs are off or used up, tickets from the inbox show a recorded run instead, marked with its date.

Choose one of these for the model:

- **Recorded runs only.** Set `DESKHAND_LIVE_RUNS_PER_DAY=0`. The host needs no key. Make the recordings on your own computer first, then commit `evals/recordings/`:

  ```bash
  uv run python -m evals.record --agent gemini
  ```

- **Live runs.** Put a key from a paid Gemini project in the host's secret settings. Google's [terms](https://ai.google.dev/gemini-api/terms) require a paid project if people in the EU, Switzerland or the UK can use the app. Set a spending cap at Google too, because the count of used runs is lost if the host clears its disk on a restart.

Run one instance, since the shops and the counts are files on its disk.

## Things to try

- **Write a ticket** as any sample customer. "Try to trick it" fills in a prompt injection.
- **Compare both** runs the baseline and the model on one ticket and says whether they agree.
- **Replay** plays back any recorded run, step by step.
- **Overview** adds up what was approved, what it cost and what the rule check caught.
- `J` and `K` move between tickets, and `Ctrl+Enter` approves.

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
| Agent loop, prompt and limits, shared by both models | `deskhand/agents/loop.py` |
| What differs between the two APIs | `deskhand/agents/claude.py`, `deskhand/agents/gemini.py` |
| Tools, scoped to the ticket's sender | `deskhand/tools.py` |
| Shop rules in plain code | `deskhand/rules.py` |
| Approval and the only code that changes an order | `deskhand/approvals.py` |
| Steps, tokens, time and cost of each run | `deskhand/recorder.py` |
| Labelled tickets and graders | `evals/` |
| Private shops and limits for a public copy | `deskhand/public.py` |
| Review screen | `web/src/` |

## Design decisions

**The model never holds a dangerous tool.** Its only way to act is `propose_action`, which writes a row for a person to review. A ticket that says "ignore your rules" has nothing to unlock.

**Identity is not a tool argument.** The sender's address comes from the ticket, so no wording can make a lookup return someone else's order. An order that belongs to another customer and an order that does not exist give the same answer.

**Rules run twice.** Once when the agent proposes, so it can correct itself, and once at approval, because the order may have changed. Approval is a single database transaction, so ten clicks pay out once. A test does exactly that.

**Every dead end reaches a person.** API errors, refusals, step limits and cost limits all turn into an escalation with the reason.

**One loop, two models.** Claude and Gemini get the same prompt, tools, rules and limits, so their scores can be compared. A model file only sends one turn and reads the answer.

**No agent framework.** The loop is about 40 lines, and its limits and records are the point of the project.

## Evaluation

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

## Limits

- The people, orders and tickets are made up, and one author wrote both the tickets and the rules.
- There are no logins. A public copy tells visitors apart by a cookie, so someone who clears it gets new runs until the daily total is reached. The reviewer states whether they are a manager, which a real deployment must take from the signed-in user.
- One ticket gets one action. A ticket with two unrelated problems needs a person.
- The graders check the decision, not how well the reply is written.
- Claude Opus 5.6 needs 30-day data retention on your Anthropic organization. Set `DESKHAND_MODEL` to use another model.
- The sample shop is frozen on 15 December 2026 so that return windows do not drift.

## Tests

```bash
uv run pytest
uv run ruff check .
```

The tests use the real Anthropic and Google SDKs with a scripted network layer, so they need no key.
