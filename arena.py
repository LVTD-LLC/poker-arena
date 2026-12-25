import argparse
import json
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from phevaluator import evaluate_cards
from pokerkit import Automation, NoLimitTexasHoldem

from router import ask, validate

DECK = [r + s for r in "23456789TJQKA" for s in "cdhs"]


def equity(hole, board, n, rng, samples=48):
    unseen = [c for c in DECK if c not in hole and c not in board]
    total = 0
    for _ in range(samples):
        draw = rng.sample(unseen, 5 - len(board) + 2 * (n - 1))
        table = board + draw[: 5 - len(board)]
        hero = evaluate_cards(*hole, *table)
        ties = 1
        for i in range(5 - len(board), len(draw), 2):
            other = evaluate_cards(*draw[i : i + 2], *table)
            if hero > other:
                break
            ties += hero == other
        else:
            total += 1 / ties
    return total / samples


def view(s, seats, history):
    i = s.actor_index
    return {
        "you": seats[i],
        "button": seats[-1],
        "seats": seats,
        "hole": list(map(repr, s.hole_cards[i])),
        "board": [repr(row[0]) for row in s.board_cards],
        "stacks": s.stacks.copy(),
        "bets": s.bets.copy(),
        "active": s.statuses.copy(),
        "pot": s.total_pot_amount,
        "call": s.checking_or_calling_amount,
        "minimum": s.min_completion_betting_or_raising_to_amount,
        "maximum": s.max_completion_betting_or_raising_to_amount,
        "history": history.copy(),
    }


def decide(v, p, rng):
    n = sum(v["active"])
    e = equity(v["hole"], v["board"], n, rng)
    if v["you"] == v["button"]:
        e += p["position"]
    pot = v["pot"] + v["call"]
    if v["minimum"] is not None:
        if e >= p["jam"]:
            return v["maximum"]
        if e >= p["raise"] / n or rng.random() < p["bluff"]:
            target = max(v["bets"]) + round(pot * p["size"])
            return min(v["maximum"], max(v["minimum"], target))
    return "call" if not v["call"] or e >= v["call"] / pot + p["margin"] else "fold"


LIVE = """Win a play-money no-limit Texas Holdem tournament. Blinds double every four
hands. Seats listed clockwise ending with button; stacks, bets and active follow
that order. Bets are this street; call is extra chips owed. Return ONLY JSON
{"action":"call"} (also checks), {"action":"fold"} (only if facing a bet), or
{"action":INTEGER} for a raise TO an amount from minimum to maximum inclusive
(not allowed when null). History: street, seat, action.\n"""


def legal(v, a):
    return (
        (a == "call" and type(a) is str)
        or (a == "fold" and type(a) is str and v["call"] > 0)
        or (
            type(a) is int
            and v["minimum"] is not None
            and v["minimum"] <= a <= v["maximum"]
        )
    )


def live(v, model):
    return ask(model, LIVE + json.dumps(v))["action"]


def play(seed, policies, remote=None):
    random.seed(seed)  # PokerKit deck; one tournament at a time per process
    rng = random.Random(seed + 10000000)
    names = list(policies)
    rng.shuffle(names)
    seats = list(range(len(names)))
    chips = dict.fromkeys(seats, 10000)
    stats = {name: Counter() for name in names}
    hand = 0
    while len(seats) > 1:
        bb = min(500 << (hand // 4), 10000 * len(names))
        hand += 1
        s = NoLimitTexasHoldem.create_state(
            tuple(Automation),
            True,
            0,
            (bb // 2, bb),
            bb,
            [chips[i] for i in seats],
            len(seats),
        )
        history = []
        entered = set()
        for seat in seats:
            stats[names[seat]]["hands"] += 1
        while s.status:
            v = view(s, seats, history)
            seat = v["you"]
            name = names[seat]
            st = stats[name]
            v.update(hand=hand, big_blind=bb)
            a = remote(v, name) if remote else decide(v, policies[name], rng)
            if a == "fold" and v["call"]:
                s.fold()
                kind = "fold"
            elif a == "call":
                s.check_or_call()
                kind = "call" if v["call"] else "check"
            elif (
                type(a) is int
                and v["minimum"] is not None
                and v["minimum"] <= a <= v["maximum"]
            ):
                s.complete_bet_or_raise_to(a)
                kind = "raise"
            else:
                raise ValueError("illegal move")
            st[kind] += 1
            st["actions"] += 1
            if kind in ("call", "raise") and not v["board"]:
                entered.add(seat)
            history.append((len(v["board"]), seat, a))
        for seat in entered:
            stats[names[seat]]["vpip"] += 1
        chips = dict(zip(seats, s.stacks, strict=True))
        if min(chips.values()) < 0 or sum(chips.values()) != 10000 * len(names):
            raise RuntimeError("chip invariant failed")
        # Next BB is the surviving player clockwise after the previous BB.
        old_bb = int(len(seats) > 2)
        order = seats[old_bb + 1 :] + seats[: old_bb + 1]
        seats = [i for i in order if chips[i]]
        if len(seats) > 2:
            seats = seats[-1:] + seats[:-1]
    winner = names[seats[0]]
    stats[winner]["wins"] += 1
    return {
        "seed": seed,
        "initial": names,
        "winner": winner,
        "hands": hand,
        "stats": stats,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--policies", default="policies.json")
    parser.add_argument("--games", type=int, default=1)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    policies = json.loads(Path(args.policies).read_text())
    if not 2 <= len(policies) <= 9:
        parser.error("need 2-9 players")
    for p in policies.values():
        validate(p)
    if args.live:
        if args.games != 1:
            parser.error("live pilot limited to one tournament")
        print(json.dumps(play(args.seed, policies, live)))
    else:
        from itertools import repeat

        with ProcessPoolExecutor(args.workers) as pool:
            for row in pool.map(
                play, range(args.seed, args.seed + args.games), repeat(policies)
            ):
                print(json.dumps(row), flush=True)
