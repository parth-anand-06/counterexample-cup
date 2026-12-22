"""Puzzle catalogue. Each displayed algorithm comes from the exact function we run."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from inspect import getsource
from itertools import combinations
from textwrap import dedent

Solver = Callable[[Sequence[int]], int | bool]


@dataclass(frozen=True)
class Challenge:
    slug: str
    title: str
    topic: str
    difficulty: str
    prompt: str
    correct: Solver
    flawed: Solver
    explanation: str

    @property
    def code(self):
        source = dedent(getsource(self.flawed)).strip()
        return source.replace(f"def {self.flawed.__name__}(", "def solve(", 1)

    def public(self):
        return dict(slug=self.slug, title=self.title, topic=self.topic,
                    difficulty=self.difficulty, prompt=self.prompt, code=self.code)


def _slices(a):
    for i in range(len(a)):
        for j in range(i + 1, len(a) + 1):
            yield a[i:j]


def _lis(a):
    return max(
        size
        for size in range(1, len(a) + 1)
        for seq in combinations(a, size)
        if all(x < y for x, y in zip(seq, seq[1:]))
    )


def _loose_lis(a):
    dp = [1] * len(a)
    for i in range(len(a)):
        for j in range(i):
            if a[j] <= a[i]:
                dp[i] = max(dp[i], dp[j] + 1)
    return max(dp)


def _empty_allowed(a):
    best = current = 0
    for x in a:
        current = max(0, current + x)
        best = max(best, current)
    return best


def _half_vote(a):
    for x in a:
        if a.count(x) * 2 >= len(a):
            return True
    return False


def _value_pairs(a):
    pairs = set()
    for i, x in enumerate(a):
        for y in a[i + 1:]:
            if x + y == 2:
                pairs.add((min(x, y), max(x, y)))
    return len(pairs)


def _shortest(a):
    return min((len(s) for s in _slices(a) if sum(s) >= 2), default=0)


def _positive_window(a):
    left = total = 0
    best = len(a) + 1
    for right, x in enumerate(a):
        total += x
        while total >= 2:
            best = min(best, right - left + 1)
            total -= a[left]
            left += 1
    return best if best <= len(a) else 0


def _distinct(a):
    return max(len(s) for s in _slices(a) if len(s) == len(set(s)))


def _backtracking_window(a):
    last = {}
    left = best = 0
    for right, x in enumerate(a):
        if x in last:
            left = last[x] + 1
        last[x] = right
        best = max(best, right - left + 1)
    return best


def _almost_palindrome(a):
    for i in range(len(a) + 1):
        rest = a[:i] + a[i + 1:]
        if rest == rest[::-1]:
            return True
    return False


def _skip_left(a):
    i, j = 0, len(a) - 1
    while i < j and a[i] == a[j]:
        i += 1
        j -= 1
    rest = a[i + 1:j + 1]
    return rest == rest[::-1]


def _reachable(a):
    reachable = {0}
    for i, step in enumerate(a):
        if i in reachable:
            reachable.update(range(i + 1, i + step + 1))
    return len(a) - 1 in reachable


def _longest_jump(a):
    i = 0
    while i < len(a) - 1:
        if a[i] <= 0:
            return False
        i += a[i]
    return True


def _rotation(a):
    target = sorted(a)
    return any(list(a[i:] + a[:i]) == target for i in range(len(a)))


def _linear_drops(a):
    drops = 0
    for i in range(1, len(a)):
        if a[i] < a[i - 1]:
            drops += 1
    return drops <= 1


CHALLENGES = (
    Challenge(
        "strictly-increasing", "Strictly Increasing", "Dynamic programming", "Easy",
        "Return the length of the longest strictly increasing subsequence. "
        "You may skip elements, but must preserve their order.",
        _lis, _loose_lis,
        "Equal values cannot extend a strictly increasing subsequence. "
        "The comparison should use < instead of <=.",
    ),
    Challenge(
        "maximum-slice", "Maximum Slice", "Arrays", "Easy",
        "Return the largest sum of any nonempty contiguous slice.",
        lambda a: max(map(sum, _slices(a))), _empty_allowed,
        "Starting at zero allows an empty slice to beat every negative sum. "
        "Initialize the best and running sums with the first element.",
    ),
    Challenge(
        "majority-vote", "Majority Vote", "Counting", "Easy",
        "Return True if one value occurs strictly more than half the time.",
        lambda a: any(a.count(x) * 2 > len(a) for x in a), _half_vote,
        "Exactly half is a tie. A majority requires twice the count to be "
        "strictly greater than the array length.",
    ),
    Challenge(
        "pair-counter", "Pair Counter", "Combinatorics", "Medium",
        "Count pairs of indices i < j for which a[i] + a[j] equals 2. "
        "Different index pairs count separately.",
        lambda a: sum(x + y == 2 for x, y in combinations(a, 2)), _value_pairs,
        "The set merges pairs with identical values. Each matching pair "
        "of positions deserves its own count.",
    ),
    Challenge(
        "one-deletion", "One Deletion", "Two pointers", "Medium",
        "Return True if deleting at most one element can make the array "
        "read the same forward and backward.",
        _almost_palindrome, _skip_left,
        "At the first mismatch, the function always removes the left element. "
        "It must also try removing the right element.",
    ),
    Challenge(
        "sorted-rotation", "Sorted Rotation", "Arrays", "Medium",
        "Return True if moving some prefix to the end, possibly moving "
        "nothing, can put the array in nondecreasing order.",
        _rotation, _linear_drops,
        "A circular ordering includes the last-to-first comparison. "
        "Missing that boundary can hide a second drop.",
    ),
    Challenge(
        "shortest-window", "Shortest Window", "Sliding window", "Hard",
        "Return the shortest length of a contiguous slice with sum at least 2. "
        "Return 0 if no such slice exists.",
        _shortest, _positive_window,
        "A negative prefix can hide a qualifying slice. Removing that prefix "
        "can raise the total even when the current sum is below 2.",
    ),
    Challenge(
        "distinct-streak", "Distinct Streak", "Sliding window", "Hard",
        "Return the length of the longest contiguous slice with no repeated values.",
        _distinct, _backtracking_window,
        "A previous occurrence can already be outside the current window. "
        "Use max(left, last[x] + 1) to keep the left edge moving forward.",
    ),
    Challenge(
        "jump-route", "Jump Route", "Greedy algorithms", "Hard",
        "Start at index 0. From index i, jump forward any positive distance "
        "up to a[i]. A nonpositive value allows no jump. Can you reach the last index?",
        _reachable, _longest_jump,
        "The longest available jump can land on a dead end. A shorter jump "
        "may reach a better launch point. Track the farthest reachable index.",
    ),
)
