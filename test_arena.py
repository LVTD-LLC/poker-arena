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

        from pilot import resume

        with TemporaryDirectory() as d:
            path = Path(d) / "1.jsonl"
            players = dict.fromkeys("abc", P)

            def shove(v, name):
                return v["maximum"] or "call"

            with self.assertRaises(SystemExit):
                resume(path, players, 1, [1], shove)
            result = resume(path, players, 1, [50], shove)
            self.assertEqual(result, play(1, players, shove))
            self.assertEqual(result, resume(path, players, 1, [0]))
