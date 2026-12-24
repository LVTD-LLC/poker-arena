"""Resumable live tournaments. Reconstruct the state before another request."""

import argparse
import json
from pathlib import Path

from arena import live, play


def resume(path, players, seed, budget, request=live):
    saved = (
        [json.loads(line) for line in path.read_text().splitlines()]
        if path.exists()
        else []
    )
    index = 0

    def step(v, name):
        nonlocal index
        if index < len(saved):
            row = saved[index]
            if row["model"] != name or row["view"] != json.loads(json.dumps(v)):
                raise ValueError("replay mismatch")
            action = row["action"]
        else:
            if not budget[0]:
                raise SystemExit("request limit reached; rerun to resume")
            budget[0] -= 1
            action = request(v, name)
            if not (
                action == "call"
                or (action == "fold" and v["call"])
                or (
                    type(action) is int
                    and v["minimum"] is not None
                    and v["minimum"] <= action <= v["maximum"]
                )
            ):
                raise ValueError("illegal move")
            with path.open("a") as f:
                print(json.dumps({"model": name, "view": v, "action": action}), file=f)
        index += 1
        return action

    return play(seed, players, step)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=1)
    parser.add_argument("--budget", type=int, default=35)
    parser.add_argument("--policies", default="heads-up.json")
    parser.add_argument("--directory", type=Path, default=Path("live"))
    args = parser.parse_args()
    args.directory.mkdir(exist_ok=True)
    players = json.loads(Path(args.policies).read_text())
    budget = [args.budget]
    for seed in range(1, args.games + 1):
        row = resume(args.directory / f"{seed}.jsonl", players, seed, budget)
        print(json.dumps(row), flush=True)
