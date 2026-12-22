"""Socket.IO integration tests with an adjustable monotonic clock."""

import unittest
from unittest.mock import Mock, patch

from app import create_app
from game import COUNTDOWN, ROUND_SECONDS


class GameTests(unittest.TestCase):
    def setUp(self):
        self.now, self.match, self.db = 100, None, Mock()
        self.app, self.io = create_app(self.db, lambda: self.now, timers=False)
        self.a, self.b = self.client(), self.client()
        self.enterContext(patch("game.choice", side_effect=lambda options: options[0]))

    def client(self):
        client = self.io.test_client(self.app)
        self.addCleanup(lambda: client.is_connected() and client.disconnect())
        return client

    def send(self, client, action, event="state", **fields):
        client.get_received()
        fields.setdefault("match", self.match)
        client.emit("play", dict(action=action, **fields))
        replies = {m["name"]: m["args"][0] for m in client.get_received()}
        self.assertIn(event, replies)
        return replies[event]

    def duel(self):
        self.seat = self.send(self.a, "create", "seat", name="Ada")
        lobby = self.send(self.b, "join", name="Ben", code=self.seat["code"])
        self.match = lobby["match"]
        self.assertEqual(self.send(self.a, "ready")["phase"], "waiting")
        start = self.send(self.b, "ready")
        self.match = start["match"]
        self.assertNotIn("puzzle", start)
        self.send(self.a, "submit", "notice", values=[0, 0])
        self.now += COUNTDOWN

    def test_shorter_wins_then_first_at_equal_length(self):
        self.duel()
        self.send(self.a, "submit", values=[0, 0, 1])
        view = self.send(self.b, "sync")
        self.assertIsNone(view["last"])
        self.assertIsNone(view["players"][0]["best"])
        self.assertEqual(view["players"][0]["length"], 3)
        self.assertNotIn("answer", view)
        self.send(self.b, "submit", values=[1, 1])
        tied = self.send(self.a, "submit", values=[0, 0])
        self.assertTrue(tied["players"][1]["leading"])
        self.now += ROUND_SECONDS
        done = self.send(self.a, "sync")
        self.assertEqual(done["players"][1]["best"]["values"], [1, 1])
        self.send(self.b, "sync")
        self.db.record.assert_called_once_with(self.match, "strictly-increasing", "Ben", 2, 0)

    def test_exact_deadline_and_rematch(self):
        self.duel()
        self.now += ROUND_SECONDS
        end = self.send(self.a, "submit", values=[1, 1])
        self.assertEqual(end["phase"], "finished")
        self.assertEqual(end["players"][0]["attempts"], 0)
        self.db.record.assert_called_once_with(self.match, "strictly-increasing", None, None, None)
        self.assertEqual(self.send(self.a, "ready")["phase"], "finished")
        new = self.send(self.b, "ready")
        self.assertNotEqual(new["match"], self.match)
        self.now += COUNTDOWN
        self.send(self.a, "submit", "notice", values=[-1])
        state = self.send(self.b, "sync", match=new["match"])
        self.assertNotEqual(state["puzzle"]["slug"], end["puzzle"]["slug"])
        self.assertTrue(all(p["attempts"] == 0 and not p["ready"] for p in state["players"]))

    def test_reconnect_and_room_isolation(self):
        self.duel()
        other = self.client()
        self.send(other, "create", "seat", name="Ada")
        self.send(self.a, "submit", values=[2, 2])
        self.a.disconnect()
        self.assertFalse(self.send(self.b, "sync")["players"][0]["online"])
        back = self.client()
        self.send(back, "resume", "notice", code=self.seat["code"], token="invalid")
        resumed = self.send(back, "resume", **self.seat)
        self.assertEqual(resumed["last"]["values"], [2, 2])
        self.assertEqual(resumed["match"], self.match)
        self.assertEqual(other.get_received(), [])

    def test_practice_validation_reveal_and_next(self):
        solo = self.send(self.a, "practice", slug="strictly-increasing")
        self.match = solo["match"]
        self.send(self.b, "join", "notice", code=solo["code"], name="Ben")
        for bad in ([], [True], [3], [0] * 7, "[]"):
            self.send(self.a, "submit", "notice", values=bad)
        self.now += 300
        result = self.send(self.a, "submit", values=[0, 1])
        self.assertFalse(result["last"]["valid"])
        self.assertEqual(result["players"][0]["attempts"], 1)
        self.assertIsNone(result["remaining"])
        self.assertTrue(self.send(self.a, "reveal")["answer"]["valid"])
        new = self.send(self.a, "next", slug="maximum-slice")
        self.assertIsNone(new["last"])
        self.assertNotIn("answer", new)
        self.db.record.assert_not_called()
