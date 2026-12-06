"""Shared pieces for the four search algorithms.

Contents
  SearchResult       what every algorithm returns when it finishes
  drain              run a search generator to the end (used by the *_search wrappers)
  path_from_parents  rebuild the route by following parent links
  verify_solution    independent checker: legal moves, correct start, goal test,
                     core kept, cost equals the number of moves
  format_trace_table render trace rows as a Markdown table
"""
from dataclasses import dataclass, field
from typing import List

from state import STEP_COST, State, check_action, is_goal

SOLVED = "SOLVED"
NO_SOLUTION = "NO SOLUTION"  # the search space was exhausted: the goal is unreachable
CUTOFF = "CUTOFF"            # a resource limit stopped the search before it finished


@dataclass
class SearchResult:
    algorithm: str
    status: str
    start: State
    states: List[State] = field(default_factory=list)   # start ... goal (empty unless SOLVED)
    actions: List[str] = field(default_factory=list)    # one entry per move
    expanded: int = 0        # states whose successors were generated (the goal is not expanded)
    generated: int = 0       # successor states produced, duplicates included
    expanded_states: List[State] = field(default_factory=list)  # in expansion order
    trace: List[dict] = field(default_factory=list)     # rows for the trace table
    notes: dict = field(default_factory=dict)           # algorithm-specific extras
    elapsed_ms: float = 0.0

    @property
    def solved(self):
        return self.status == SOLVED

    @property
    def cost(self):
        return len(self.actions) * STEP_COST if self.solved else None


def drain(generator, trace=None, events=None):
    """Run a search generator to the end and return its SearchResult.

    Every event is appended to `events` (if given). Trace rows are appended to `trace`.
    """
    try:
        while True:
            event = next(generator)
            if events is not None:
                events.append(event)
            if trace is not None and event.trace_row is not None:
                trace.append(event.trace_row)
    except StopIteration as finished:
        result = finished.value
        if trace is not None:
            result.trace = trace
        return result


def path_from_parents(parent, goal):
    """Follow parent links from goal back to the start.

    parent maps each state to None (the start) or to (previous_state, action).
    Returns (states, actions) in forward order.
    """
    states, actions = [], []
    node = goal
    while True:
        states.append(node)
        link = parent[node]
        if link is None:
            break
        previous, action = link
        actions.append(action)
        node = previous
    states.reverse()
    actions.reverse()
    return states, actions


def solved_result(name, start, states, actions, expanded, generated, expanded_states, notes=None):
    return SearchResult(
        algorithm=name,
        status=SOLVED,
        start=start,
        states=list(states),
        actions=list(actions),
        expanded=expanded,
        generated=generated,
        expanded_states=list(expanded_states),
        notes=notes or {},
    )


def failed_result(name, start, status, expanded, generated, expanded_states, notes=None):
    return SearchResult(
        algorithm=name,
        status=status,
        start=start,
        expanded=expanded,
        generated=generated,
        expanded_states=list(expanded_states),
        notes=notes or {},
    )


def labels(states):
    """Comma-separated state labels for trace rows; '(empty)' for no states."""
    return ", ".join(s.label() for s in states) if states else "(empty)"


def make_row(step, state_text, decisions, frontier_text):
    return {
        "Step": step,
        "State": state_text,
        "Successor decisions": decisions,
        "Frontier after step": frontier_text,
    }


TRACE_COLUMNS = ("Step", "State", "Successor decisions", "Frontier after step")


def format_trace_table(rows, columns=TRACE_COLUMNS):
    """Render trace rows (dicts) as a Markdown table."""
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(row.get(col, "")) for col in columns) + " |")
    return "\n".join(lines)


def verify_solution(result, station):
    """Independently check a returned result. Returns a list of problems (empty = valid)."""
    problems = []
    if not result.solved:
        if result.states or result.actions:
            problems.append("a search that did not succeed must not return a path")
        return problems

    states, actions = result.states, result.actions
    if states[0] != result.start:
        problems.append(f"path starts at {states[0].label()}, not at the initial state {result.start.label()}")
    if len(states) != len(actions) + 1:
        problems.append("the number of states does not match the number of actions + 1")
        return problems

    total_cost = 0
    for i, action in enumerate(actions):
        current, expected = states[i], states[i + 1]
        legal, reason, next_state = check_action(current, action, station)
        if not legal:
            problems.append(f"move {i + 1}: {action} from {current.label()} is illegal ({reason})")
        elif next_state != expected:
            problems.append(f"move {i + 1}: {action} from {current.label()} gives {next_state.label()}, not {expected.label()}")
        else:
            total_cost += STEP_COST
        if current.has_core and not expected.has_core:
            problems.append(f"move {i + 1}: the power core was lost")

    if not is_goal(states[-1], station):
        problems.append(f"final state {states[-1].label()} fails the goal test")
    if total_cost != result.cost:
        problems.append(f"path cost {result.cost} does not equal the summed step costs {total_cost}")
    return problems
