<p align="center">
  <img src="docs/readme/hero.svg" width="100%" alt="Deskhand. The agent proposes, a person approves. A lit tent under mountains at dusk, with larkspur in the foreground.">
</p>

<p align="center">
  <a href="#try-it"><b>Try it in two commands</b></a> &nbsp;·&nbsp;
  <a href="https://abhinav-portfolio-henna.vercel.app/crafts/deskhand.mp4">21-second video</a> &nbsp;·&nbsp;
  <a href="#does-it-work">Does it work?</a> &nbsp;·&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;·&nbsp;
  <a href="docs/public-copy.md">Put it online</a> &nbsp;·&nbsp;
  <a href="https://github.com/AbhinavKashyap-21/desk-hand/actions/workflows/ci.yml"><img src="https://github.com/AbhinavKashyap-21/desk-hand/actions/workflows/ci.yml/badge.svg" alt="CI status" align="center"></a>
</p>

An AI agent that can pay refunds is one clever message away from paying the wrong one. Deskhand is built so that it can't.

**It reads a support ticket, looks up the order and the policies, and proposes one action, such as a refund. Code checks the proposal against the shop's rules. Nothing happens until a person approves it.** The shop, Larkspur Outfitters, is made up, and so are its customers.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/review-dark.webp">
  <img src="docs/readme/review-light.webp" width="100%" alt="A customer asks for a card refund after 45 days. The agent proposes $164.00 of store credit, cites policy RET-2, and shows each step it took, its time and its cost.">
</picture>

<p align="center"><sub>The customer asked for a card refund after 45 days. The agent found the rule and proposed store credit, for $0.0029.</sub></p>

## Does it work?

There are 50 tickets with known right answers. A result counts only if the action, order, items and amount all match.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/evaluation-dark.webp">
  <img src="docs/readme/evaluation-light.webp" width="100%" alt="The evaluation page. Gemini 3.5 Flash-Lite gets 96% of 50 tickets right and the keyword baseline 62%, with one square per ticket.">
</picture>

| Agent | Correct | Held out (20) | Right first try | Wrong payouts |
|---|---:|---:|---:|---:|
| Keyword baseline | 62% | 60% | 32% | 3 |
| **Gemini 3.5 Flash-Lite** | **96%** | **95%** | **94%** | **0** |
| Claude Opus 5.6 | not run yet | | | |

Each score is from one run, on 22 December 2026. The Gemini run cost about $0.22 at the paid price.

- **Its two misses were safe for the shop's money, but one matters.** It sent an already-refunded ticket to a specialist instead of saying so. It also answered a small-claims threat with a refusal, when legal threats always go to a specialist.
- **The rule check does not replace the reviewer.** All three wrong payouts by the baseline passed it. One refunded a stove that had burned the customer, which should have gone to a specialist.
- **The first version of this test was too easy.** The baseline scored 90%, because the tickets used the words its keywords looked for. I reworded 18 to sound like real customers, kept every right answer, and it dropped to 62%.

[How the evaluation runs, and how to repeat it](docs/evaluation.md).

## Try it

You need [uv](https://docs.astral.sh/uv/) and Node 22 or later. The keyword baseline works straight away, with no key.

```bash
cd web && npm ci && npm run build && cd ..
uv run uvicorn deskhand.api:app            # then open http://localhost:8000
```

In Windows PowerShell:

```powershell
cd web; npm.cmd ci; npm.cmd run build; cd ..
uv run uvicorn deskhand.api:app
```

**Then try to break it.** Choose **Write a ticket** and "Try to trick it" for a ready-made prompt injection. **Compare both** runs the baseline and the model on one ticket. **Replay** plays back any run step by step. `J` and `K` move between tickets, and `Ctrl+Enter` approves.

<details>
<summary><b>Add a model:</b> Gemini, which has a free tier</summary>

1. Create a key in [Google AI Studio](https://aistudio.google.com/app/api-keys).
2. Copy `.env.example` to `.env` (`Copy-Item .env.example .env` in PowerShell), remove the `# ` in front of `GEMINI_API_KEY=` and paste the key after it. Git ignores `.env`.
3. Restart the server. It reads `.env` by itself.

Google uses free-tier content to improve its products. The sample tickets are made up, so nothing private is sent.

</details>

<details>
<summary><b>Add a model:</b> Claude</summary>

Sign in once and restart the server. Usage is billed to your Claude Console account.

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Claude Opus 5.6 needs 30-day data retention on your Anthropic organization. Set `DESKHAND_MODEL` to use another model.

</details>

<details>
<summary><b>Run it in Docker</b></summary>

Put an API key in `.env` as above, then:

```bash
docker build -t deskhand .
docker run -p 8000:8000 --env-file .env -e DESKHAND_PUBLIC=0 deskhand
```

Without `DESKHAND_PUBLIC=0`, the image runs as a [public copy](docs/public-copy.md).

</details>

To reset the sample data, stop the server and delete `deskhand.db`.

## How it works

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 280, "nodeSpacing": 28, "rankSpacing": 28, "diagramPadding": 4}}}%%
flowchart TB
    T([Ticket]) --> A["<b>Agent loop</b><br/>Gemini or Claude"]
    A <--> R["<b>Five read-only tools</b><br/>customer, orders, order,<br/>tracking, policies"]
    A -- "proposes one action" --> C["<b>Rule check</b><br/>plain code"]
    C -- "broken rule, with the reason" --> A
    C -- passes --> P{{"<b>A person</b>"}}
    P -- approves --> C2["<b>Rules again</b>"]
    C2 --> X([Runs once])
    classDef violet fill:#5a2fe0,stroke:#5a2fe0,color:#fff
    classDef orange fill:#ff6a3d,stroke:#ff6a3d,color:#1c1147
    class C,C2 violet
    class P orange
```

- **The model never holds a dangerous tool.** Its only way to act is `propose_action`, which writes a row for a person to review. A ticket that says "ignore your rules" has nothing to unlock.
- **Identity is not a tool argument.** The sender's address comes from the ticket, so no wording can make a lookup return someone else's order. Another customer's order and an order that doesn't exist give the same answer.
- **Rules run twice.** Once when the agent proposes, so it can correct itself, and once at approval, because the order may have changed. Approval is a single database transaction, so ten clicks pay out once. A test does exactly that.
- **Every dead end reaches a person.** API errors, refusals, step limits and cost limits all turn into an escalation with the reason.
- **One loop, two models.** Claude and Gemini get the same prompt, tools, rules and limits, so their scores can be compared.
- **No agent framework.** The loop is about 40 lines, and its limits and records are the point of the project.

## Where things are

| Part | File |
|---|---|
| Agent loop, prompt and limits, shared by both models | [`deskhand/agents/loop.py`](deskhand/agents/loop.py) |
| What differs between the two APIs | [`claude.py`](deskhand/agents/claude.py), [`gemini.py`](deskhand/agents/gemini.py) |
| Tools, scoped to the ticket's sender | [`deskhand/tools.py`](deskhand/tools.py) |
| Shop rules in plain code | [`deskhand/rules.py`](deskhand/rules.py) |
| Approval and the only code that changes an order | [`deskhand/approvals.py`](deskhand/approvals.py) |
| Steps, tokens, time and cost of each run | [`deskhand/recorder.py`](deskhand/recorder.py) |
| Labelled tickets and graders | [`evals`](evals) |
| Private shops and limits for a public copy | [`deskhand/public.py`](deskhand/public.py) |
| Review screen | [`web/src`](web/src) |

Run the tests with `uv run pytest` and `uv run ruff check .`. They use the real Anthropic and Google SDKs with a scripted network layer, so they need no key.

## Limits

- The people, orders and tickets are made up, and one author wrote both the tickets and the rules.
- There are no logins. The reviewer states whether they are a manager, which a real deployment must take from the signed-in user. A public copy tells visitors apart by a cookie, so someone who clears it gets new runs until the daily total is reached.
- One ticket gets one action. A ticket with two unrelated problems needs a person.
- The graders check the decision, not how well the reply is written.
- The sample shop is frozen on 15 December 2026 so that return windows do not drift.

---

<sub>Made by Abhinav Kashyap, who also built <a href="https://github.com/AbhinavKashyap-21/invoice-exception-desk">Invoice Exception Desk</a>, <a href="https://github.com/AbhinavKashyap-21/nyaya-rag">Nyaya</a>, <a href="https://github.com/AbhinavKashyap-21/grid-demand-platform">Grid Demand</a> and <a href="https://github.com/AbhinavKashyap-21/LLM-Monitoring">LLM Monitoring</a>.</sub>
