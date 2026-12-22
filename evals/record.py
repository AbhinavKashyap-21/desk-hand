"""Save real model runs on the demo inbox, for a public copy that shows recorded runs.

python -m evals.record --agent gemini

Tickets that already have a recording are skipped, so a stopped command can be run again.
"""

import argparse
import sys

from deskhand import agents, recordings, runner, seed


def record(agent: agents.Agent, case: dict) -> dict:
    """One run on a fresh shop, as in the evaluation."""
    conn = seed.fresh()
    try:
        seed.add_ticket(conn, case)
        runner.claim(conn, case["id"])
        return recordings.capture(conn, runner.run(conn, case["id"], agent))
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--agent", choices=[n for n in agents.NAMES if n != "baseline"], required=True
    )
    args = parser.parse_args()
    if missing := agents.missing(args.agent):
        print(missing, file=sys.stderr)
        return 2

    agent = agents.make(args.agent)
    saved = recordings.load(args.agent)
    cases = [c for c in seed.load_cases() if c.get("inbox") and c["id"] not in saved]
    for case in cases:
        recording = record(agent, case)
        if recording["run"]["status"] != "completed":
            print(f"Stopped at {case['id']}. {recording['run']['error']}", file=sys.stderr)
            print("Run the same command again to do the rest.", file=sys.stderr)
            return 1
        # A right answer or a wrong one, the first run is the one that is kept.
        saved[case["id"]] = recording
        recordings.save(args.agent, saved)
        print(f"{len(saved):>3} {case['id']}")
    print(f"Saved {len(saved)} recordings in {recordings.path_for(args.agent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
