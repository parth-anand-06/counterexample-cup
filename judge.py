"""Exhaustive bounded counterexample judge. Never evaluate player-supplied code."""

from functools import cache
from itertools import product

from challenges import CHALLENGES

VALUES = (-1, 0, 1, 2)
LIMIT = 6
PUZZLES = {p.slug: p for p in CHALLENGES}


def evaluate(puzzle, values):
    if type(values) is not list or not 1 <= len(values) <= LIMIT:
        raise ValueError("Use an array with 1 to 6 numbers.")
    if any(type(x) is not int or x not in VALUES for x in values):
        raise ValueError("Only the integers -1, 0, 1 and 2 are allowed.")
    expected = puzzle.correct(values)
    actual = puzzle.flawed(values)
    return dict(values=values, expected=expected, actual=actual, valid=actual != expected)


@cache
def minimum(slug):
    puzzle = PUZZLES[slug]
    for size in range(1, LIMIT + 1):
        for candidate in product(VALUES, repeat=size):
            result = evaluate(puzzle, list(candidate))
            if result["valid"]:
                return result
    raise RuntimeError(f"{slug} has no counterexample in the accepted domain")
