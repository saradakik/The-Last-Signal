"""A* graph search with f(n) = g(n) + h(n).

OPEN list:     a binary heap (heapq). Entries are (f, h, counter, state, g_at_push).
Tie-breaking:  smallest f first; among equal f, smallest h (closer to the goal);
               among equal (f, h), the earliest-pushed entry (FIFO via counter).
               The tuple is therefore always comparable and the run is deterministic.
CLOSED list:   a set of states that have been expanded.
Goal test:     when a state is popped from OPEN (not when it is generated).
               This is what makes A* return an optimal path when h is admissible.
Cheaper path:  when a successor is generated with g_new < g[state], g and parent are
               updated and a new OPEN entry is pushed. The old entry becomes stale and
               is skipped when popped (its g no longer matches g[state]).
               With a consistent heuristic, a CLOSED state never gets a cheaper g; the
               code raises an error if that assumption is ever violated.
Path:          rebuilt from parent links once the goal is popped.

astar_events() is the search itself, written as a generator (one event per pop).
"""
import heapq
import itertools

from algorithms.common import (CUTOFF, NO_SOLUTION, drain, failed_result, make_row, path_from_parents,
                               solved_result)
from algorithms.events import EXPAND, FAIL, GOAL, INIT, SKIP, SearchEvent, Successor
from heuristics import heuristic as default_heuristic
from state import initial_state, is_goal, successors, validate_state

NAME = "A*"


def astar_events(station, start=None, max_expansions=None, heuristic_fn=None):
    h_of = default_heuristic if heuristic_fn is None else heuristic_fn
    start = initial_state(station) if start is None else validate_state(start, station)

    g = {start: 0}
    parent = {start: None}
    counter = itertools.count()
    h_start = h_of(start, station)
    open_heap = [(h_start, h_start, next(counter), start, 0)]
    closed = set()
    expanded_log = []
    expanded = generated = repeated = 0

    def live_entries():
        live = [e for e in open_heap if e[3] not in closed and e[4] == g[e[3]]]
        live.sort()
        return live

    def open_text():
        return ", ".join(f"{e[3].label()} (g={e[4]},h={e[1]},f={e[0]})" for e in live_entries()) or "(empty)"

    def open_states():
        return tuple(e[3] for e in live_entries())

    def open_detail():
        return tuple((e[3], e[4], e[1], e[0]) for e in live_entries())

    yield SearchEvent(NAME, INIT, state=start, g=0, h=h_start, f=h_start, frontier=open_states(),
                      open_detail=open_detail(), text=f"search initialised at {start.label()}, h={h_start}")

    while open_heap:
        f_value, h_value, _tie, state, g_at_push = heapq.heappop(open_heap)

        if state in closed or g_at_push != g[state]:
            repeated += 1
            note = "stale OPEN entry (already expanded or a cheaper g is known): skipped"
            yield SearchEvent(NAME, SKIP, state=state, g=g_at_push, h=h_value, f=f_value,
                              frontier=open_states(), open_detail=open_detail(), expanded=expanded,
                              generated=generated, repeated=repeated, text=note,
                              trace_row=make_row("-", state.label(), note, open_text()))
            continue

        g_state = g[state]
        if is_goal(state, station):
            note = "goal test passed (carrying core, at control room): stop"
            yield SearchEvent(NAME, GOAL, state=state, depth=g_state, g=g_state, h=0, f=g_state,
                              frontier=open_states(), open_detail=open_detail(), expanded=expanded,
                              generated=generated, repeated=repeated, text=note,
                              trace_row=make_row("goal", f"{state.label()} (g={g_state},h=0,f={g_state})", note,
                                                 open_text()))
            states, actions = path_from_parents(parent, state)
            return solved_result(NAME, start, states, actions, expanded, generated, expanded_log)

        if max_expansions is not None and expanded >= max_expansions:
            yield SearchEvent(NAME, FAIL, state=state, frontier=open_states(), expanded=expanded,
                              generated=generated, repeated=repeated,
                              text=f"expansion budget of {max_expansions} reached: cutoff")
            return failed_result(NAME, start, CUTOFF, expanded, generated, expanded_log)

        closed.add(state)
        expanded += 1
        expanded_log.append(state)
        decisions = []
        verdicts = []
        succs = successors(state, station)
        for action, nxt, cost in succs:
            generated += 1
            g_new = g_state + cost
            if nxt in closed:
                if g_new < g[nxt]:
                    raise RuntimeError(f"heuristic is not consistent: cheaper path to closed state {nxt.label()}")
                repeated += 1
                decisions.append(f"{action}->{nxt.label()} ignored (already closed)")
                verdicts.append(Successor(action, nxt, "closed"))
                continue
            if nxt not in g or g_new < g[nxt]:
                kind = "add" if nxt not in g else "UPDATE (cheaper path)"
                verdict = "new" if nxt not in g else "updated"
                g[nxt] = g_new
                parent[nxt] = (state, action)
                h_nxt = h_of(nxt, station)
                heapq.heappush(open_heap, (g_new + h_nxt, h_nxt, next(counter), nxt, g_new))
                decisions.append(f"{action}->{nxt.label()} {kind} g={g_new} h={h_nxt} f={g_new + h_nxt}")
                verdicts.append(Successor(action, nxt, verdict))
            else:
                repeated += 1
                decisions.append(f"{action}->{nxt.label()} no improvement (g={g_new} >= {g[nxt]})")
                verdicts.append(Successor(action, nxt, "no better path"))

        text = "; ".join(decisions) or "no legal moves"
        yield SearchEvent(NAME, EXPAND, state=state, depth=g_state, g=g_state, h=h_value, f=f_value,
                          successors=tuple(verdicts), frontier=open_states(), open_detail=open_detail(),
                          expanded=expanded, generated=generated, repeated=repeated, text=text,
                          trace_row=make_row(expanded, f"{state.label()} (g={g_state},h={h_value},f={f_value})",
                                             text, open_text()))

    yield SearchEvent(NAME, FAIL, frontier=(), expanded=expanded, generated=generated, repeated=repeated,
                      text="OPEN list empty: no route to the control room with the core")
    return failed_result(NAME, start, NO_SOLUTION, expanded, generated, expanded_log)


def astar_search(station, start=None, trace=None, max_expansions=None, heuristic_fn=None, events=None):
    """Run A* to the end. heuristic_fn(state, station) defaults to the Manhattan heuristic."""
    return drain(astar_events(station, start, max_expansions, heuristic_fn), trace=trace, events=events)
