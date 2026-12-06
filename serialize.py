"""Turns search runs into plain JSON-friendly dictionaries for the browser console.

The browser never runs a search. It asks for a run, receives the complete list of
events the generator produced (init, expansions, skips, IDS iteration markers,
goal / failure), and then plays them back, forwards or backwards.

Each event also carries `parent`: the state whose expansion put this state into the
frontier (or, for IDS, the previous state on the recursion path). It is only used
to draw the search tree.
"""
import statistics
import time

from algorithms import ALGORITHMS, EVENT_SOURCES
from algorithms.common import verify_solution
from algorithms.events import EXPAND, GOAL, ITER_START
from analysis import audit_all_heuristics, heuristic_audit, reachable_states
from heuristics import HEURISTICS
from state import initial_state

MAX_EVENTS = 20000
ALGORITHM_KEYS = tuple(ALGORITHMS)


def _s(state):
    return [state.node, 1 if state.has_core else 0]


def event_to_dict(index, event, parent):
    out = {
        "i": index, "kind": event.kind, "text": event.text,
        "state": _s(event.state) if event.state is not None else None,
        "depth": event.depth,
        "expanded": event.expanded, "generated": event.generated, "repeated": event.repeated,
        "frontier": [_s(s) for s in event.frontier],
        "succ": [{"to": s.state.node, "core": 1 if s.state.has_core else 0, "verdict": s.verdict}
                 for s in event.successors],
        "parent": _s(parent) if parent is not None else None,
    }
    if event.g is not None:
        out.update(g=event.g, h=event.h, f=event.f)
    if event.open_detail:
        out["open"] = [[*_s(st), g, h, f] for st, g, h, f in event.open_detail]
    if event.iteration is not None:
        out["iteration"] = event.iteration
        out["iterExpanded"] = event.iteration_expanded
    if event.ids_outcome:
        out["outcome"] = event.ids_outcome
    return out


def _search_kwargs(key, heuristic_key):
    if key == "astar":
        return {"heuristic_fn": HEURISTICS[heuristic_key][1]}
    return {}


def run_events(station, key, heuristic_key="blueprint", max_events=MAX_EVENTS):
    """Run one search generator to the end. Returns (event dicts, SearchResult or None, truncated)."""
    if heuristic_key not in HEURISTICS:
        raise ValueError(f"unknown heuristic {heuristic_key!r}")
    _name, make = EVENT_SOURCES[key]
    generator = make(station, **_search_kwargs(key, heuristic_key))
    events, result, truncated = [], None, False
    last_pusher = {}  # state -> the expanded state that most recently put it into the frontier
    while True:
        try:
            event = next(generator)
        except StopIteration as finished:
            result = finished.value
            break
        parent = None
        if event.kind == ITER_START:
            last_pusher.clear()
        if event.kind in (EXPAND, GOAL) and event.state is not None:
            if key == "ids":
                path = event.frontier
                if event.kind == EXPAND and len(path) >= 2:
                    parent = path[-2]
            else:
                parent = last_pusher.get(event.state)
        if event.kind == EXPAND:
            for s in event.successors:
                if s.verdict in ("new", "updated", "pushed"):
                    last_pusher[s.state] = event.state
        events.append(event_to_dict(len(events), event, parent))
        if len(events) >= max_events:
            truncated = True
            generator.close()
            break
    return events, result, truncated


def result_to_dict(result, station):
    if result is None:
        return None
    problems = verify_solution(result, station)
    out = {
        "algorithm": result.algorithm, "status": result.status, "cost": result.cost,
        "expanded": result.expanded, "generated": result.generated,
        "path": [_s(s) for s in result.states], "actions": list(result.actions),
        "verification": problems, "elapsedMs": round(result.elapsed_ms, 4),
    }
    if "iterations" in result.notes:
        out["iterations"] = result.notes["iterations"]
    return out


def run_payload(station, key, heuristic_key="blueprint"):
    events, result, truncated = run_events(station, key, heuristic_key)
    return {
        "algorithm": key, "heuristic": heuristic_key, "truncated": truncated,
        "start": _s(initial_state(station)),
        "events": events,
        "result": result_to_dict(result, station),
    }


def timed(key, station, heuristic_key, repeat=7):
    """Median wall-clock time of a full run, plus the first run's result."""
    _name, search = ALGORITHMS[key]
    kwargs = _search_kwargs(key, heuristic_key)
    timings, first = [], None
    for run in range(repeat):
        began = time.perf_counter()
        result = search(station, **kwargs)
        timings.append((time.perf_counter() - began) * 1000.0)
        if run == 0:
            first = result
    first.elapsed_ms = statistics.median(timings)
    return first


def compare_payload(station, heuristic_key="blueprint"):
    rows = []
    for key in ALGORITHM_KEYS:
        result = timed(key, station, heuristic_key)
        row = result_to_dict(result, station)
        row["key"] = key
        rows.append(row)
    distance, edges = reachable_states(station)
    audit = heuristic_audit(station, HEURISTICS[heuristic_key][1])
    return {
        "heuristic": heuristic_key,
        "rows": rows,
        "stateSpace": {"states": len(distance), "edges": edges, "goalStates": audit["goal_states"],
                       "compartments": len(station.nodes), "hatches": len(station.hatches),
                       "sealed": len(station.sealed)},
        "heuristics": audit_all_heuristics(station),
    }
