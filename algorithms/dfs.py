"""Depth-First Search (graph search with an explicit LIFO stack).

Frontier:     a Python list used as a stack. push = append, pop = pop().
Successor
order:        successors are generated in ACTIONS order (UP, DOWN, LEFT, RIGHT).
              They are pushed in REVERSE order, so UP is on top of the stack and
              is expanded first. Stack display is bottom -> top.
Goal test:    when a state is popped (expansion time), like BFS.
Cycles and
duplicates:   closed set. A state is marked closed when it is popped and expanded.
              A popped state that is already closed is skipped (repeated state),
              and successors that are already closed are not pushed (repeated).
Parents:      parent[] is written at pop time, using the (parent, action) pair that
              was pushed with the entry being expanded. The route is therefore
              always a real path in the search tree.
Limits:       the state space is finite (rows x cols x 2), so no depth limit is
              needed. max_expansions is an optional budget for experiments.

dfs_events() is the search itself, written as a generator (one event per pop).
"""
from algorithms.common import (CUTOFF, NO_SOLUTION, drain, failed_result, labels, make_row,
                               path_from_parents, solved_result)
from algorithms.events import EXPAND, FAIL, GOAL, INIT, SKIP, SearchEvent, Successor
from state import initial_state, is_goal, successors, validate_state

NAME = "DFS"


def dfs_events(station, start=None, max_expansions=None):
    start = initial_state(station) if start is None else validate_state(start, station)
    stack = [(start, None, None)]  # entries: (state, parent_state, action_that_produced_it)
    closed = set()
    parent = {}
    depth = {}
    expanded_log = []
    expanded = generated = repeated = 0

    def stack_text():
        return labels([entry[0] for entry in stack])

    def stack_states():
        return tuple(entry[0] for entry in stack)

    yield SearchEvent(NAME, INIT, state=start, frontier=stack_states(),
                      text=f"search initialised at {start.label()}")

    while stack:
        state, previous, action = stack.pop()

        if state in closed:
            repeated += 1
            note = "popped a duplicate (already expanded): skipped"
            yield SearchEvent(NAME, SKIP, state=state, depth=depth.get(state, 0), frontier=stack_states(),
                              expanded=expanded, generated=generated, repeated=repeated, text=note,
                              trace_row=make_row("-", state.label(), note, stack_text()))
            continue

        closed.add(state)
        parent[state] = None if previous is None else (previous, action)
        depth[state] = 0 if previous is None else depth[previous] + 1

        if is_goal(state, station):
            note = "goal test passed (carrying core, at control room): stop"
            yield SearchEvent(NAME, GOAL, state=state, depth=depth[state], frontier=stack_states(),
                              expanded=expanded, generated=generated, repeated=repeated, text=note,
                              trace_row=make_row("goal", state.label(), note, stack_text()))
            states, actions = path_from_parents(parent, state)
            return solved_result(NAME, start, states, actions, expanded, generated, expanded_log)

        if max_expansions is not None and expanded >= max_expansions:
            yield SearchEvent(NAME, FAIL, state=state, frontier=stack_states(), expanded=expanded,
                              generated=generated, repeated=repeated,
                              text=f"expansion budget of {max_expansions} reached: cutoff")
            return failed_result(NAME, start, CUTOFF, expanded, generated, expanded_log)

        expanded += 1
        expanded_log.append(state)
        succs = successors(state, station)
        generated += len(succs)

        decisions = []
        verdicts = []
        for act, nxt, _cost in succs:
            if nxt in closed:
                repeated += 1
                decisions.append(f"{act}->{nxt.label()} not pushed (already expanded)")
                verdicts.append(Successor(act, nxt, "closed"))
            else:
                decisions.append(f"{act}->{nxt.label()} pushed")
                verdicts.append(Successor(act, nxt, "pushed"))
        # Reverse order: the first successor in ACTIONS order ends up on top of the stack.
        for act, nxt, _cost in reversed(succs):
            if nxt not in closed:
                stack.append((nxt, state, act))

        text = "; ".join(decisions) or "no legal moves"
        yield SearchEvent(NAME, EXPAND, state=state, depth=depth[state], successors=tuple(verdicts),
                          frontier=stack_states(), expanded=expanded, generated=generated, repeated=repeated,
                          text=text, trace_row=make_row(expanded, state.label(), text, stack_text()))

    yield SearchEvent(NAME, FAIL, frontier=(), expanded=expanded, generated=generated, repeated=repeated,
                      text="stack empty: no route to the control room with the core")
    return failed_result(NAME, start, NO_SOLUTION, expanded, generated, expanded_log)


def dfs_search(station, start=None, trace=None, max_expansions=None, events=None):
    """Run DFS to the end. trace receives table rows; events receives every SearchEvent."""
    return drain(dfs_events(station, start, max_expansions), trace=trace, events=events)
