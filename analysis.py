"""Analysis helpers: state-space size, exact remaining costs, and a heuristic audit.

These functions do NOT take part in the searches. They check by brute force the
claims made about the state space and about the heuristics.
"""
from collections import deque

from heuristics import HEURISTICS, heuristic
from state import initial_state, is_goal, successors


def reachable_states(station, start=None):
    """Sweep the whole reachable state space. Returns (distance, edge_count) from `start`."""
    start = initial_state(station) if start is None else start
    distance = {start: 0}
    queue = deque([start])
    edges = 0
    while queue:
        state = queue.popleft()
        for _action, nxt, _cost in successors(state, station):
            edges += 1
            if nxt not in distance:
                distance[nxt] = distance[state] + 1
                queue.append(nxt)
    return distance, edges


def true_cost_to_goal(state, station):
    """Exact optimal remaining cost from `state` to any goal state (None if no goal is reachable)."""
    distance = {state: 0}
    queue = deque([state])
    while queue:
        node = queue.popleft()
        if is_goal(node, station):
            return distance[node]
        for _action, nxt, _cost in successors(node, station):
            if nxt not in distance:
                distance[nxt] = distance[node] + 1
                queue.append(nxt)
    return None


def heuristic_audit(station, heuristic_fn=heuristic, start=None):
    """Check admissibility (h <= h*) and consistency (h(n) <= c + h(n')) on every reachable state."""
    distance, edges = reachable_states(station, start)
    states = list(distance)
    admissible_violations, consistency_violations, true_cost = [], [], {}

    for state in states:
        h_value = heuristic_fn(state, station)
        exact = true_cost_to_goal(state, station)
        true_cost[state] = exact
        if exact is not None and h_value > exact:
            admissible_violations.append((state.label(), h_value, exact))

    for state in states:
        for _action, nxt, cost in successors(state, station):
            if heuristic_fn(state, station) > cost + heuristic_fn(nxt, station):
                consistency_violations.append((state.label(), nxt.label()))

    goals = [s for s in states if is_goal(s, station)]
    return {
        "states": len(states),
        "edges": edges,
        "goal_states": len(goals),
        "goal_h_is_zero": all(heuristic_fn(g, station) == 0 for g in goals),
        "admissible_violations": admissible_violations,
        "consistency_violations": consistency_violations,
        "distance": distance,
        "true_cost": true_cost,
    }


def layer_table(distance):
    """Rows (depth, number of states at that depth)."""
    counts = {}
    for depth in distance.values():
        counts[depth] = counts.get(depth, 0) + 1
    return sorted(counts.items())


def audit_all_heuristics(station):
    """Summary of the audit for every registered heuristic (used by the console and the CLI)."""
    rows = []
    for key, (label, fn, _description) in HEURISTICS.items():
        audit = heuristic_audit(station, fn)
        rows.append({
            "key": key, "label": label,
            "admissible": not audit["admissible_violations"],
            "consistent": not audit["consistency_violations"],
        })
    return rows
