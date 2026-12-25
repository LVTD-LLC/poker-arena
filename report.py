"""Aggregate completed tournaments only."""

import json
import sys
from collections import Counter
from math import sqrt

rows = [json.loads(line) for line in sys.stdin]
n = len(rows)
names = rows[0]["initial"]
assert len({r["seed"] for r in rows}) == n
assert all(set(r["initial"]) == set(names) and r["winner"] in names for r in rows)
print(n, "games;", sum(r["hands"] for r in rows), "hands")
for name in sorted(names, key=lambda x: -sum(r["winner"] == x for r in rows)):
    stats = Counter()
    for r in rows:
        stats.update(r["stats"][name])
    p = stats["wins"] / n
    z = 1.96
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    width = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    print(
        f"{name}: {stats['wins']} wins ({p:.1%}, Wilson 95% {center - width:.1%}–{center + width:.1%}), "
        f"VPIP {stats['vpip'] / stats['hands']:.1%}, raises/actions {stats['raise'] / stats['actions']:.1%}, "
        f"{stats['actions']} decisions"
        + (
            f", unusable answers {stats['illegal'] / stats['actions']:.1%}, "
            f"${stats['cost']:.2f}, {stats['seconds'] / stats['actions']:.1f}s/decision"
            if "seconds" in stats
            else ""
        )
    )
