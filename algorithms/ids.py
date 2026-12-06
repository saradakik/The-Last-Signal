"""Iterative Deepening Search (IDS).

IDS runs depth-limited DFS with limits 0, 1, 2, ... until a goal is found.

Each iteration is a fresh search:
  * new bookkeeping object (expansion counters, best-depth table, log),
  * the recursion starts again from the initial state.

Cycle handling uses a best-depth table, not a plain visited set:
  best_depth[state] = the smallest depth at which `state` was expanded
  in THIS iteration.
  A new visit at depth d is skipped only if best_depth[state] <= d, because the
  earlier visit had at least as much remaining depth budget (limit - depth)
  and already failed to find a goal.
  A visit at a SHALLOWER depth is expanded again, so a deeper earlier visit can
  never block a shallower path. This also stops cycles: along one recursion
  path the depth strictly increases, so a state already on the path (at a smaller
  depth) is skipped.

Outcomes of the depth-limited search below a node:
  list of (action, state) pairs  -> SUCCESS: path from the node to a goal
  _CUT                           -> CUTOFF: the limit was reached below this node
  _FAIL                          -> FAILURE: no goal below this node, and no cutoff

ids_events() is a generator: the recursion uses `yield from`, so every expansion,
repeat and iteration boundary is reported as it happens.
"""
from algorithms.common import CUTOFF, NO_SOLUTION, drain, failed_result, make_row, solved_result
from algorithms.events import EXPAND, GOAL, ITER_END, ITER_START, SKIP, SearchEvent, Successor
from state import initial_state, is_goal, successors, validate_state

NAME = "IDS"
_CUT = "cutoff"
_FAIL = "failure"


class _IterationBookkeeping:
    """Everything that is reset between iterations."""

    def __init__(self, expanded_offset, generated_offset):
        self.best_depth = {}      # state -> smallest depth at which it was expanded in this iteration
        self.expanded = 0
        self.generated = 0
        self.repeated = 0
        self.expansion_log = []   # (depth, state) pairs in expansion order
        self.path = []            # states currently on the recursion path
        self.expanded_offset = expanded_offset    # totals from earlier iterations
        self.generated_offset = generated_offset
        self.repeated_offset = 0

    def expanded_total(self):
        return self.expanded_offset + self.expanded

    def generated_total(self):
        return self.generated_offset + self.generated

    def repeated_total(self):
        return self.repeated_offset + self.repeated


def _depth_limited(state, depth, limit, station, book):
    """Generator: yields events; returns a list of (action, state), _CUT or _FAIL."""
    if is_goal(state, station):
        yield SearchEvent(NAME, GOAL, state=state, depth=depth, frontier=tuple(book.path),
                          expanded=book.expanded_total(), generated=book.generated_total(),
                          repeated=book.repeated_total(), iteration=limit,
                          iteration_expanded=book.expanded,
                          text=f"goal reached at depth {depth} (limit {limit}): stop")
        return []
    if depth == limit:
        return _CUT

    seen_at = book.best_depth.get(state)
    if seen_at is not None and seen_at <= depth:
        book.repeated += 1
        yield SearchEvent(NAME, SKIP, state=state, depth=depth, frontier=tuple(book.path),
                          expanded=book.expanded_total(), generated=book.generated_total(),
                          repeated=book.repeated_total(), iteration=limit,
                          iteration_expanded=book.expanded,
                          text=f"already expanded at depth {seen_at} in this iteration with at least this budget: skipped")
        return _FAIL  # earlier visit had at least this much budget and found nothing

    book.best_depth[state] = depth
    book.expanded += 1
    book.expansion_log.append((depth, state))
    book.path.append(state)
    children = successors(state, station)
    yield SearchEvent(NAME, EXPAND, state=state, depth=depth,
                      successors=tuple(Successor(a, n, "explore") for a, n, _c in children),
                      frontier=tuple(book.path), expanded=book.expanded_total(),
                      generated=book.generated_total(), repeated=book.repeated_total(),
                      iteration=limit, iteration_expanded=book.expanded,
                      text=f"depth {depth} of limit {limit}: exploring {len(children)} successor(s)")

    cutoff_seen = False
    for action, nxt, _cost in children:
        book.generated += 1
        outcome = yield from _depth_limited(nxt, depth + 1, limit, station, book)
        if outcome is _CUT:
            cutoff_seen = True
        elif outcome is not _FAIL:
            book.path.pop()
            return [(action, nxt)] + outcome
    book.path.pop()
    return _CUT if cutoff_seen else _FAIL


def ids_events(station, start=None, max_depth=None):
    """Generator version of IDS. Yields iteration markers, expansions, repeats and the result."""
    start = initial_state(station) if start is None else validate_state(start, station)
    # Safety cap: a path with no repeated state has at most (rows*cols*2 - 1) moves.
    depth_cap = max_depth if max_depth is not None else 2 * station.height * station.width

    iterations = []
    total_expanded = total_generated = total_repeated = 0
    all_expanded = []

    limit = 0
    while limit <= depth_cap:
        yield SearchEvent(NAME, ITER_START, depth=0, iteration=limit, expanded=total_expanded,
                          generated=total_generated, repeated=total_repeated,
                          text=f"iteration {limit}: depth limit {limit}; bookkeeping cleared")
        book = _IterationBookkeeping(total_expanded, total_generated)
        book.repeated_offset = total_repeated
        outcome = yield from _depth_limited(start, 0, limit, station, book)

        total_expanded += book.expanded
        total_generated += book.generated
        total_repeated += book.repeated
        all_expanded.extend(state for _depth, state in book.expansion_log)

        if outcome is _CUT:
            label = "CUTOFF"
        elif outcome is _FAIL:
            label = "FAILURE"
        else:
            label = f"SUCCESS (goal at depth {len(outcome)})"

        iterations.append({
            "limit": limit,
            "expanded": book.expanded,
            "generated": book.generated,
            "outcome": label,
            "expansion_order": " ".join(f"{d}:{s.label()}" for d, s in book.expansion_log) or "(none)",
        })
        row = {
            "Depth limit": limit,
            "Expansions (depth:state, in order)": iterations[-1]["expansion_order"],
            "Expanded": book.expanded,
            "Generated": book.generated,
            "Outcome": label,
        }
        yield SearchEvent(NAME, ITER_END, depth=0, iteration=limit, iteration_expanded=book.expanded,
                          expanded=total_expanded, generated=total_generated, repeated=total_repeated,
                          ids_outcome=label, text=f"iteration {limit} finished: {label}; {book.expanded} expansion(s)",
                          trace_row=row)

        if not (outcome is _CUT or outcome is _FAIL):
            states = [start] + [s for _action, s in outcome]
            actions = [a for a, _s in outcome]
            return solved_result(NAME, start, states, actions, total_expanded, total_generated,
                                 all_expanded, notes={"iterations": iterations})

        if outcome is _FAIL:
            return failed_result(NAME, start, NO_SOLUTION, total_expanded, total_generated,
                                 all_expanded, notes={"iterations": iterations})
        limit += 1

    return failed_result(NAME, start, CUTOFF, total_expanded, total_generated, all_expanded,
                         notes={"iterations": iterations})


def ids_search(station, start=None, trace=None, max_depth=None, events=None):
    """Run IDS to the end. trace receives one row per iteration; events receives every SearchEvent."""
    return drain(ids_events(station, start, max_depth), trace=trace, events=events)
