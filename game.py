"""Single-process room state. The Socket.IO adapter serializes transitions."""

import re
from dataclasses import dataclass, field
from collections import deque
from secrets import choice, token_hex, token_urlsafe

from judge import PUZZLES, evaluate, minimum
from replay import trace_steps

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ROUND_SECONDS = 60
COUNTDOWN = 3


def alias(value):
    name = value.strip() if isinstance(value, str) else ""
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,16}", name):
        raise ValueError("Choose 1–16 letters, numbers, underscores or dashes.")
    return name


@dataclass
class Player:
    name: str
    sid: str | None
    token: str = field(default_factory=lambda: token_urlsafe(24))
    ready: bool = False
    attempts: int = 0
    best: dict | None = None
    last: dict | None = None
    order: int = 0
    elapsed: int = 0

    def reset(self):
        self.ready = False
        self.attempts = self.elapsed = self.order = 0
        self.best = self.last = None


class Room:
    def __init__(self, code, mode, first, now):
        self.code = code
        self.mode = mode
        self.players = [first]
        self.match = token_hex(16)
        self.phase = "waiting"
        self.puzzle = None
        self.started = self.deadline = 0
        self.touched = now
        self.history = deque(maxlen=60)
        self.sequence = 0
        self.saved = None

    def join(self, player):
        if self.mode != "duel" or self.phase != "waiting" or len(self.players) >= 2:
            raise ValueError("This room is full or already playing.")
        if player.name.lower() == self.players[0].name.lower():
            raise ValueError("That name is already in this room.")
        self.players.append(player)

    def start(self, now, slug=None):
        if self.mode == "duel":
            previous = self.puzzle.slug if self.puzzle else None
            slug = choice([key for key in PUZZLES if key != previous])
        if not isinstance(slug, str) or slug not in PUZZLES:
            raise ValueError("Choose a puzzle from the list.")
        self.puzzle = PUZZLES[slug]
        self.match = token_hex(16)
        self.phase = "playing"
        self.history.clear()
        self.sequence = 0
        self.saved = None
        self.started = now + (COUNTDOWN if self.mode == "duel" else 0)
        self.deadline = self.started + ROUND_SECONDS if self.mode == "duel" else None
        for player in self.players:
            player.reset()

    def ready(self, player, now):
        if self.mode != "duel" or self.phase not in ("waiting", "finished"):
            raise ValueError("This round is already running.")
        player.ready = True
        if len(self.players) == 2 and all(p.sid and p.ready for p in self.players):
            self.start(now)

    def submit(self, player, values, now):
        if self.phase != "playing" or now < self.started:
            raise ValueError("Wait for the round to start.")
        if self.deadline is not None and now >= self.deadline:
            raise ValueError("Time is up.")
        result = evaluate(self.puzzle, values)
        player.attempts += 1
        player.last = result
        elapsed = round((now - self.started) * 1000)
        self.history.append(dict(name=player.name, elapsed=elapsed, **result))
        if result["valid"] and (not player.best or len(values) < len(player.best["values"])):
            self.sequence += 1
            player.best = result
            player.order = self.sequence
            player.elapsed = elapsed

    def replay(self, index):
        if self.phase != "finished" or type(index) is not int or not -1 <= index < len(self.history):
            raise ValueError("Choose a completed attempt to replay.")
        example = minimum(self.puzzle.slug) if index == -1 else self.history[index]
        return dict(match=self.match, index=index,
                    steps=trace_steps(self.puzzle, example["values"]))

    def leader(self):
        contenders = [p for p in self.players if p.best]
        return min(contenders, key=lambda p: (len(p.best["values"]), p.order), default=None)

    def finish(self, now):
        if self.phase != "playing":
            return None
        self.phase = "finished"
        self.touched = now
        if self.mode == "duel":
            winner = self.leader()
            return (self.match, self.puzzle.slug, winner.name if winner else None,
                    len(winner.best["values"]) if winner else None,
                    winner.elapsed if winner else None)
        return None

    def view(self, viewer, now):
        done = self.phase == "finished"
        leader = self.leader()
        players = [
            dict(name=p.name, online=bool(p.sid), ready=p.ready, attempts=p.attempts,
                 length=len(p.best["values"]) if p.best else None,
                 leading=leader is p, me=p is viewer,
                 best=p.best if done or p is viewer else None)
            for p in self.players
        ]
        state = dict(code=self.code, mode=self.mode, phase=self.phase, match=self.match,
                     players=players, last=viewer.last, saved=self.saved,
                     countdown=max(0, round((self.started - now) * 1000)),
                     remaining=max(0, round((self.deadline - now) * 1000))
                     if self.deadline is not None and not done else None)
        if self.puzzle and now >= self.started:
            state["puzzle"] = self.puzzle.public()
        if done:
            state["history"] = list(self.history)
            state["answer"] = minimum(self.puzzle.slug)
            state["explanation"] = self.puzzle.explanation
        return state
