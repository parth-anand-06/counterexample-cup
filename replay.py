"""Collect line-by-line snapshots for a known puzzle function on this thread."""

import sys


def trace_steps(puzzle, values):
    function = puzzle.flawed
    target = function.__code__
    steps = []

    def snapshot(frame, event, result):
        if event in ("line", "return"):
            # Snapshot now so list and dictionary mutations do not rewrite earlier steps.
            variables = {key: repr(value) for key, value in frame.f_locals.items()
                         if key != "a"}
            if event == "return":
                variables["return"] = repr(result)
            steps.append(dict(line=frame.f_lineno - target.co_firstlineno + 1,
                              variables=variables))
        return snapshot

    def on_call(frame, event, result):
        if frame.f_code is target and event == "call":
            return snapshot

    previous = sys.gettrace()
    try:
        sys.settrace(on_call)
        function(list(values))
    finally:
        sys.settrace(previous)
    return steps
