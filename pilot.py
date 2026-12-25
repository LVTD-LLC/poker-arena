"""Resumable live tournaments. Reconstruct the state before another request."""

import argparse
import json
import multiprocessing
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from arena import LIVE, legal, play
from router import PAID, call, parse


class Stop(Exception):
    """Request or spend budget reached; rerun to resume."""


class Budget:
    """Shared by all workers. Stops 5 cents early to cover requests in flight."""

    def __init__(self, requests, usd=0.0, spent=0.0):
        self.requests = multiprocessing.Value("q", requests)
        self.spent = multiprocessing.Value("d", spent)
        self.usd = usd

    def take(self):
        with self.requests.get_lock():
            if self.requests.value <= 0 or self.spent.value > max(0, self.usd - 0.05):
                raise Stop
            self.requests.value -= 1

    def charge(self, cost):
        with self.spent.get_lock():
            self.spent.value += cost


def request(v, name):
    """One model decision. Transient failures retry; a bad answer is kept as is."""
    start = time.monotonic()
    for attempt in range(6):
        try:
            text, cost = call(name, LIVE + json.dumps(v))
            break
        except (OSError, KeyError, TypeError, json.JSONDecodeError):
            if attempt == 5:
                raise
            time.sleep(2**attempt)
    try:
        action = parse(text)["action"]
    except (ValueError, KeyError, TypeError):
        action = None
    seconds = round(time.monotonic() - start, 2)
    return action, {"cost": cost, "seconds": seconds, "raw": text[:200]}


def resume(path, players, seed, budget, request=request):
    saved = (
        [json.loads(line) for line in path.read_text().splitlines()]
        if path.exists()
        else []
    )
    index = 0
    extra = {name: Counter() for name in players}

    def step(v, name):
        nonlocal index
        if index < len(saved):
            row = saved[index]
            if row["model"] != name or row["view"] != json.loads(json.dumps(v)):
                raise ValueError("replay mismatch")
        else:
            budget.take()
            answer, meta = request(v, name)
            budget.charge(meta.get("cost", 0))
            if answer == "check" and not v["call"]:
                answer = "call"
            row = {"model": name, "view": v, "action": answer, **meta}
            if not legal(v, answer):
                # An unusable answer checks when free and folds otherwise.
                row.update(action="fold" if v["call"] else "call", illegal=True)
            with path.open("a") as f:
                print(json.dumps(row), file=f)
        index += 1
        extra[name]["illegal"] += row.get("illegal", False)
        extra[name]["cost"] += row.get("cost", 0)
        extra[name]["seconds"] += row.get("seconds", 0)
        return row["action"]

    result = play(seed, players, step)
    for name in players:
        result["stats"][name].update(extra[name])
    return result


def init(*state):
    global STATE
    STATE = state


def work(seed):
    directory, players, budget = STATE
    return resume(directory / f"{seed}.jsonl", players, seed, budget)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=1)
    parser.add_argument("--budget", type=int, default=35, help="new requests")
    parser.add_argument("--usd", type=float, default=0, help="total spend cap")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--policies", default="heads-up.json")
    parser.add_argument("--directory", type=Path, default=Path("live"))
    args = parser.parse_args()
    players = list(json.loads(Path(args.policies).read_text()))
    paid = [name in PAID for name in players]
    if any(paid) and not (all(paid) and 0 < args.usd <= 10):
        parser.error("paid rosters are all paid and need --usd up to 10")
    if not any(paid) and args.workers != 1:
        parser.error("free routes are paced for one worker")
    args.directory.mkdir(parents=True, exist_ok=True)
    spent = sum(
        json.loads(line).get("cost", 0)
        for path in args.directory.glob("*.jsonl")
        for line in path.read_text().splitlines()
    )
    budget = Budget(args.budget, args.usd, spent)
    rows, failed = [], {}
    with ProcessPoolExecutor(
        args.workers, initializer=init, initargs=(args.directory, players, budget)
    ) as pool:
        jobs = {pool.submit(work, seed): seed for seed in range(1, args.games + 1)}
        for job in as_completed(jobs):
            try:
                rows.append(job.result())
            except (Stop, OSError, LookupError, TypeError, ValueError) as e:
                # Keep other tournaments running; a rerun resumes this one.
                failed[jobs[job]] = repr(e)
            if (len(rows) + len(failed)) % 25 == 0:
                print(len(rows), "done", f"${budget.spent.value:.4f}", file=sys.stderr)
    for row in sorted(rows, key=lambda row: row["seed"]):
        print(json.dumps(row))
    print(
        f"{len(rows)} of {args.games} finished; ${budget.spent.value:.4f} spent in total",
        file=sys.stderr,
    )
    if failed:
        print(Counter(failed.values()).most_common(5), file=sys.stderr)
        sys.exit("unfinished tournaments; rerun to resume")
