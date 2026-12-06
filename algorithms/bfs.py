"""Breadth-First Search (graph search with a FIFO queue).

Frontier:      FIFO queue (collections.deque). New successors join the back;
               the next state to expand is taken from the front.
Goal test:     when a state is taken off the queue (expansion time).
Duplicates:    parent[] records a state the first time it is generated. Later
               generations of the same state are skipped (counted as repeated).
               This is the closed set for BFS, and it is safe because every move
               costs 1: the first time a state is generated it is reached by a
               shortest path.
Path:          rebuilt from parent links once the goal is dequeued.

bfs_events() is the search itself, written as a generator: it yields one event
per expansion and the goal or failure at the end. bfs_search() runs it to the end.
"""
from collections import deque

from algorithms.common import (CUTOFF, NO_SOLUTION, drain, failed_result, labels, make_row,
                               path_from_parents, solved_result)
from algorithms.events import EXPAND, FAIL, GOAL, INIT, SearchEvent, Successor
from state import initial_state, is_goal, successors, validate_state

NAME = "BFS"


def bfs_events(station, start=None, max_expansions=None):
    start = initial_state(station) if start is None else validate_state(start, station)
    parent = {start: None}
    depth = {start: 0}
    queue = deque([start])
    expanded_log = []
    expanded = generated = repeated = 0

    yield SearchEvent(NAME, INIT, state=start, frontier=tuple(queue),
                      text=f"search initialised at {start.label()}")

    while queue:
        state = queue.popleft()
        if is_goal(state, station):
            note = "goal test passed (carrying core, at control room): stop"
            yield SearchEvent(NAME, GOAL, state=state, depth=depth[state], frontier=tuple(queue),
                              expanded=expanded, generated=generated, repeated=repeated, text=note,
                              trace_row=make_row("goal", state.label(), note, labels(queue)))
            states, actions = path_from_parents(parent, state)
            return solved_result(NAME, start, states, actions, expanded, generated, expanded_log)

        if max_expansions is not None and expanded >= max_expansions:
            yield SearchEvent(NAME, FAIL, state=state, frontier=tuple(queue), expanded=expanded,
                              generated=generated, repeated=repeated,
                              text=f"expansion budget of {max_expansions} reached: cutoff")
            return failed_result(NAME, start, CUTOFF, expanded, generated, expanded_log)

        expanded += 1
        expanded_log.append(state)
        decisions = []
        verdicts = []
        succs = successors(state, station)
        for action, nxt, _cost in succs:
            generated += 1
            if nxt in parent:
                repeated += 1
                decisions.append(f"{action}->{nxt.label()} duplicate, skipped")
                verdicts.append(Successor(action, nxt, "duplicate"))
            else:
                parent[nxt] = (state, action)
                depth[nxt] = depth[state] + 1
                queue.append(nxt)
                decisions.append(f"{action}->{nxt.label()} enqueued")
                verdicts.append(Successor(action, nxt, "new"))
        text = "; ".join(decisions) or "no legal moves"
        yield SearchEvent(NAME, EXPAND, state=state, depth=depth[state], successors=tuple(verdicts),
                          frontier=tuple(queue), expanded=expanded, generated=generated, repeated=repeated,
                          text=text, trace_row=make_row(expanded, state.label(), text, labels(queue)))

    yield SearchEvent(NAME, FAIL, frontier=(), expanded=expanded, generated=generated, repeated=repeated,
                      text="queue empty: no route to the control room with the core")
    return failed_result(NAME, start, NO_SOLUTION, expanded, generated, expanded_log)


def bfs_search(station, start=None, trace=None, max_expansions=None, events=None):
    """Run BFS to the end. trace receives table rows; events receives every SearchEvent."""
    return drain(bfs_events(station, start, max_expansions), trace=trace, events=events)
