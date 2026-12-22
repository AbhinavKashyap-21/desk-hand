"""Run an agent over the labelled tickets and save the scores.

python -m evals.run --agent baseline
python -m evals.run --agent claude --split dev
python -m evals.run --agent gemini --resume

If a model's limit stops a run part way, the finished tickets are kept, and --resume does the rest.
"""

import argparse
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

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


def _line(result: dict) -> str:
    return json.dumps(result, ensure_ascii=False) + "\n"


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--agent", choices=agents.NAMES, required=True)
    parser.add_argument("--split", choices=["dev", "held_out", "all"], default="all")
    parser.add_argument("--limit", type=int, help="only run the first N tickets")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--budget", type=float, default=10.0, help="stop starting tickets above this many dollars"
    )
    parser.add_argument(
        "--resume", action="store_true", help="keep the tickets a stopped run finished"
    )
    args = parser.parse_args()

    if missing := agents.missing(args.agent):
        print(missing, file=sys.stderr)
        return 2

    cases = [c for c in seed.load_cases() if args.split in ("all", c["split"])][: args.limit]
    agent = agents.make(args.agent)
    name = agent.model or agent.name
    unfinished = config.RESULTS_DIR / f"{name}.unfinished.jsonl"
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    wanted = {c["id"] for c in cases}
    results = [r for r in _read(unfinished) if r["id"] in wanted] if args.resume else []
    done = {r["id"] for r in results}
    if done:
        print(f"Keeping {len(done)} finished tickets.")
    unfinished.write_text("".join(map(_line, results)), encoding="utf-8")
    problems: list[str] = []
    lock = threading.Lock()

    def work(case: dict) -> None:
        # After a failure the rest would most likely fail too, so do not start them.
        spent = sum(r["cost_usd"] for r in results)
        if case["id"] in done or problems or spent >= args.budget:
            return
        r = run_case(agent, case)
        with lock:
            if r["error"]:
                problems.append(r["error"])
                return
            results.append(r)
            with unfinished.open("a", encoding="utf-8") as f:
                f.write(_line(r))
            mark = "ok  " if r["correct"] else "MISS"
            count = f"{len(results)}/{len(cases)}"
            action = r["got"]["action"]
            print(
                f"{count:>5} {mark} {r['id']} {r['category']:<12} {action:<13} ${r['cost_usd']:.4f}"
            )

    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(work, cases))
    results.sort(key=lambda r: r["id"])

    if len(results) < len(cases):
        why = problems[0] if problems else "The budget was reached."
        print(f"\nStopped at {len(results)} of {len(cases)} tickets. {why}", file=sys.stderr)
        print("Run the same command with --resume to do the rest.", file=sys.stderr)
        return 1

    now = datetime.now(UTC)
    complete = args.split == "all" and args.limit is None
    out = {
        "agent": agent.name,
        "model": agent.model,
        "effort": config.EFFORT if agent.model else None,
        "ran_at": now.isoformat(timespec="seconds"),
        "complete": complete,
        "summary": report(results),
        "results": results,
    }
    path = config.RESULTS_DIR / f"{name}-{now:%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    unfinished.unlink()

    for group, s in out["summary"].items():
        first = f"first try {s['first_try']:.0%}"
        print(
            f"{group:<24} {s['correct']:>5.0%} of {s['tickets']:<3} {first}  wrong payouts {s['wrong_payouts']}"
        )
    print(
        f"Total ${out['summary']['all']['total_cost_usd']:.2f}. Saved {path.relative_to(config.ROOT)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
