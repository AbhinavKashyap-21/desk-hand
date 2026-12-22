"""Run an agent over the labelled tickets and save the scores.

python -m evals.run --agent baseline
python -m evals.run --agent claude --split dev
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from deskhand import agents, config, runner, seed

from . import graders


def run_case(agent: agents.Agent, case: dict) -> dict:
    """Each ticket gets its own fresh shop, so tickets cannot affect each other."""
    conn = seed.fresh()
    try:
        seed.add_ticket(conn, case)
        runner.claim(conn, case["id"])
        return graders.grade(conn, runner.run(conn, case["id"], agent), case)
    finally:
        conn.close()


def report(results: list[dict]) -> dict:
    groups = {"all": results}
    for key in ("split", "category"):
        for value in dict.fromkeys(r[key] for r in results):
            groups[f"{key}:{value}"] = [r for r in results if r[key] == value]
    return {name: graders.summarise(rows) for name, rows in groups.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", choices=["baseline", "claude"], required=True)
    parser.add_argument("--split", choices=["dev", "held_out", "all"], default="all")
    parser.add_argument("--limit", type=int, help="only run the first N tickets")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--budget", type=float, default=10.0, help="stop starting tickets above this many dollars"
    )
    args = parser.parse_args()

    if args.agent == "claude" and not config.claude_configured():
        print("Claude needs an Anthropic login or API key. See the README.", file=sys.stderr)
        return 2

    cases = [c for c in seed.load_cases() if args.split in ("all", c["split"])][: args.limit]
    agent = agents.make(args.agent)
    results: list[dict] = []

    def work(case: dict) -> None:
        if sum(r["cost_usd"] for r in results) >= args.budget:
            return
        r = run_case(agent, case)
        results.append(r)
        mark = "ok  " if r["correct"] else "MISS"
        print(f"{mark} {r['id']} {r['category']:<12} {r['got']['action']:<13} ${r['cost_usd']:.4f}")

    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(work, cases))
    results.sort(key=lambda r: r["id"])

    failed = [r for r in results if r["error"]]
    if failed:
        print(
            f"\n{len(failed)} runs failed: {failed[0]['error']} Nothing was saved.", file=sys.stderr
        )
        return 1

    now = datetime.now(UTC)
    complete = len(results) == len(cases) and args.split == "all" and args.limit is None
    out = {
        "agent": agent.name,
        "model": agent.model,
        "effort": config.EFFORT if agent.model else None,
        "ran_at": now.isoformat(timespec="seconds"),
        "complete": complete,
        "summary": report(results),
        "results": results,
    }
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = config.RESULTS_DIR / f"{agent.model or agent.name}-{now:%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")

    for name, s in out["summary"].items():
        first = f"first try {s['first_try']:.0%}"
        print(
            f"{name:<24} {s['correct']:>5.0%} of {s['tickets']:<3} {first}  wrong payouts {s['wrong_payouts']}"
        )
    print(
        f"Total ${out['summary']['all']['total_cost_usd']:.2f}. Saved {path.relative_to(config.ROOT)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
