"""Persistence checks use an isolated database and never alter player results."""

import tempfile
import unittest
from pathlib import Path

from storage import Results


class StandingsTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "test.sqlite3"
        self.db = Results(self.path)

    def test_repeated_finish_and_no_winner(self):
        self.db.record("one", "pair-counter", "Ada", 3, 3100)
        self.db.record("one", "pair-counter", "Ben", 3, 2500)
        self.db.record("two", "pair-counter", None, None, None)
        self.assertEqual(Results(self.path).leaders(),
                         [dict(name="ada", wins=1, fastest=3100)])

    def test_rank_by_wins_then_fastest_winning_submission(self):
        for i, (name, elapsed) in enumerate([
            ("Parrot", 1000), ("Owl", 4000), ("OWL", 3000), ("Finch", 900)
        ]):
            self.db.record(str(i), "strictly-increasing", name, 2, elapsed)
        self.assertEqual(self.db.leaders(), [
            dict(name="owl", wins=2, fastest=3000),
            dict(name="finch", wins=1, fastest=900),
            dict(name="parrot", wins=1, fastest=1000),
        ])
