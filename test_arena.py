import random
import unittest

from arena import equity, play
from router import ask, validate

P = dict(margin=0.1, jam=0.7, bluff=0.1, size=1, position=0.05, **{"raise": 1.5})


class Tests(unittest.TestCase):
    def test_tied_board(self):
        self.assertEqual(
            equity(["2c", "3c"], ["As", "Ks", "Qs", "Js", "Ts"], 4, random.Random(1)),
            0.25,
        )

    def test_privacy_and_heads_up(self):
        def bot(v, name):
            self.assertEqual(len(v["hole"]), 2)
            self.assertNotIn("hole_cards", v)
            if not v["history"]:
                self.assertEqual(v["you"], v["button"])
            return v["maximum"] or "call"

        row = play(42, {"x": P, "y": P}, bot)
        self.assertEqual(sum(s["wins"] for s in row["stats"].values()), 1)

    def test_replay(self):
        group = dict.fromkeys("abcd", P)
        for i in range(5):
            self.assertEqual(play(i, group), play(i, group))

    def test_illegal(self):
        with self.assertRaises(ValueError):
            play(1, dict.fromkeys("abc", P), lambda *_: -1)
        with self.assertRaises(ValueError):
            validate(dict(P, bluff=2))
        with self.assertRaises(ValueError):
            ask("other/model", "hello")

    def test_resume(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from pilot import Budget, Stop, resume

        with TemporaryDirectory() as d:
            path = Path(d) / "1.jsonl"
            players = dict.fromkeys("abc", P)

            def shove(v, name):
                return v["maximum"] or "call"

            def paid(v, name):
                return shove(v, name), {"cost": 0.25}

            with self.assertRaises(Stop):
                resume(path, players, 1, Budget(1, 1), paid)
            budget = Budget(50, 9, 0.25)
            result = resume(path, players, 1, budget, paid)
            self.assertGreater(budget.spent.value, 0.25)
            for name in players:
                self.assertFalse(result["stats"][name].pop("illegal"))
                del result["stats"][name]["cost"], result["stats"][name]["seconds"]
            self.assertEqual(result, play(1, players, shove))
            with self.assertRaises(Stop):
                resume(Path(d) / "2.jsonl", players, 2, Budget(50, 0.3, 0.3), paid)

    def test_bad_answers(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from pilot import Budget, resume

        with TemporaryDirectory() as d:
            path = Path(d) / "1.jsonl"
            players = dict.fromkeys("abc", P)
            row = resume(path, players, 1, Budget(999), lambda *_: ("raise", {}))
            stats = row["stats"]
            self.assertEqual(
                sum(s["illegal"] for s in stats.values()),
                sum(s["actions"] for s in stats.values()),
            )
            self.assertFalse(any(s["raise"] for s in stats.values()))
            self.assertEqual(row, resume(path, players, 1, Budget(0)))

            def passive(v, name):
                return "fold" if v["call"] else "check", {}

            row = resume(Path(d) / "2.jsonl", players, 1, Budget(999), passive)
            self.assertFalse(any(s["illegal"] for s in row["stats"].values()))

    def test_routes(self):
        from router import PAID, call

        with self.assertRaises(ValueError):
            call("openai/gpt-6.3-astra", "hello")
        with self.assertRaises(ValueError):
            ask(next(iter(PAID)), "hello")
