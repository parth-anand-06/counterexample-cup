"""Exhaust the finite input domain and check every solution and replay."""

import sys
import unittest
from itertools import product

from challenges import CHALLENGES
from game import Player, Room
from judge import LIMIT, PUZZLES, VALUES, evaluate, minimum
from replay import trace_steps


class JudgeTests(unittest.TestCase):
    def test_all_49140_cases(self):
        self.assertEqual(len(PUZZLES), len(CHALLENGES))
        expected_minima = {
            "strictly-increasing": 2, "maximum-slice": 1, "majority-vote": 2,
            "pair-counter": 3, "one-deletion": 3, "sorted-rotation": 3,
            "shortest-window": 2, "distinct-streak": 4, "jump-route": 4,
        }
        for slug, puzzle in PUZZLES.items():
            with self.subTest(slug=slug):
                counts = [0] * (LIMIT + 1)
                total = 0
                for size in range(1, LIMIT + 1):
                    for a in product(VALUES, repeat=size):
                        row = evaluate(puzzle, list(a))
                        self.assertEqual(row["values"], list(a))
                        self.assertIs(type(row["actual"]), type(row["expected"]))
                        counts[size] += int(row["valid"])
                        total += 1
                self.assertEqual(total, 5460)
                self.assertLess(sum(counts), total)
                smallest = next(i for i, count in enumerate(counts) if count)
                self.assertEqual(smallest, expected_minima[slug])
                example = minimum(slug)
                self.assertEqual(len(example["values"]), smallest)
                self.assertTrue(example["valid"])

    def test_no_coercion(self):
        for value in (None, 1, {}, True, [False], ["1"], [1.0], [[1]], [-2], [], [0] * 7):
            with self.assertRaises(ValueError):
                evaluate(CHALLENGES[0], value)

    def test_snapshots_match_displayed_function(self):
        previous = sys.gettrace()
        for slug, puzzle in PUZZLES.items():
            example = minimum(slug)
            steps = trace_steps(puzzle, example["values"])
            lines = len(puzzle.code.splitlines())
            self.assertTrue(all(1 <= s["line"] <= lines for s in steps))
            self.assertEqual(steps[-1]["variables"]["return"], repr(example["actual"]))
            self.assertIs(sys.gettrace(), previous)

    def test_replay_is_bounded_and_only_available_at_reveal(self):
        player = Player("Ada", "test")
        room = Room("TEST", "solo", player, 0)
        room.start(0, "strictly-increasing")
        for i in range(61):
            room.submit(player, [1, 1], i)
        self.assertNotIn("history", room.view(player, 61))
        with self.assertRaises(ValueError):
            room.replay(0)
        room.finish(61)
        self.assertEqual(len(room.view(player, 61)["history"]), 60)
        self.assertEqual(room.history[0]["elapsed"], 1000)
        for invalid in (True, 60, -2, "0"):
            with self.assertRaises(ValueError):
                room.replay(invalid)
        self.assertEqual(room.replay(0)["steps"][-1]["variables"]["return"], "2")
