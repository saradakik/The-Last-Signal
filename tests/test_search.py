"""Model, search and heuristic tests for THE LAST SIGNAL.

Run from the project folder:   python -m unittest discover -s tests -v
No third-party packages are needed.
"""
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from algorithms import ALGORITHMS, EVENT_SOURCES  # noqa: E402
from algorithms.astar import astar_search  # noqa: E402
from algorithms.common import CUTOFF, NO_SOLUTION, SOLVED, SearchResult, verify_solution  # noqa: E402
from analysis import heuristic_audit, reachable_states, true_cost_to_goal  # noqa: E402
from heuristics import HEURISTICS, heuristic, straight_line  # noqa: E402
from state import State, check_action, initial_state, is_goal, successors, validate_state  # noqa: E402
from station import InvalidStationError, Station, list_scenarios, load_station  # noqa: E402

KESTREL_OPTIMAL = 11
RING_OPTIMAL = 13


def tiny(sealed=(), **overrides):
    data = {
        "key": "tiny", "title": "tiny",
        "compartments": [{"id": "A", "name": "A", "x": 0, "y": 0, "kind": "dock"},
                         {"id": "B", "name": "B", "x": 100, "y": 0, "kind": "room"},
                         {"id": "C", "name": "C", "x": 200, "y": 0, "kind": "vault"},
                         {"id": "D", "name": "D", "x": 100, "y": 100, "kind": "room"},
                         {"id": "E", "name": "E", "x": 200, "y": 100, "kind": "engine"}],
        "hatches": [["A", "B"], ["B", "C"], ["B", "D"], ["D", "E"], ["C", "E"]],
        "start": "A", "core": "C", "engine": "E",
    }
    data.update(overrides)
    return Station(data, sealed=list(sealed))


def random_station(rng, n=9, extra=6):
    """A random connected vessel on a loose layout; start, core and engine are distinct."""
    comps = [{"id": f"N{i}", "name": f"N{i}", "x": rng.randint(0, 900), "y": rng.randint(0, 500), "kind": "room"} for i in range(n)]
    hatches = {tuple(sorted((f"N{i}", f"N{rng.randrange(i)}"))) for i in range(1, n)}
    for _ in range(extra):
        a, b = rng.sample(range(n), 2)
        hatches.add(tuple(sorted((f"N{a}", f"N{b}"))))
    start, core, engine = rng.sample(range(n), 3)
    hatches = sorted(hatches)
    sealed = [list(h) for h in hatches if rng.random() < 0.25]
    return Station({"key": "rnd", "compartments": comps, "hatches": [list(h) for h in hatches],
                    "start": f"N{start}", "core": f"N{core}", "engine": f"N{engine}"}, sealed=sealed)


class StationTests(unittest.TestCase):
    def test_all_scenarios_load(self):
        keys = list_scenarios()
        self.assertGreaterEqual(len(keys), 3)
        for key in keys:
            station = load_station(key)
            self.assertEqual(len(station.nodes), len(station.info))

    def test_kestrel_layout(self):
        s = load_station("kestrel")
        self.assertEqual((s.start, s.core, s.engine), ("MAINT", "VAULT", "ENGC"))
        self.assertTrue(s.route_exists())
        self.assertEqual(len(s.sealed), 4)

    def test_successor_order_is_clockwise_from_twelve_oclock(self):
        s = tiny()
        # from B: C is to the right (3 o'clock), D below (6 o'clock), A to the left (9 o'clock)
        self.assertEqual(s.neighbors("B"), ["C", "D", "A"])

    def test_sealed_hatch_is_not_a_successor_but_stays_on_the_blueprint(self):
        s = tiny(sealed=[["B", "C"]])
        self.assertNotIn("C", s.neighbors("B"))
        self.assertTrue(s.has_hatch("B", "C"))
        self.assertEqual(s.blueprint_dist("B", "C"), 1)

    def test_check_action_reasons(self):
        s = tiny(sealed=[["B", "C"]])
        legal, reason, nxt = check_action(State("B", False), "C", s)
        self.assertFalse(legal); self.assertIsNone(nxt); self.assertIn("sealed", reason)
        legal, reason, _ = check_action(State("A", False), "E", s)
        self.assertFalse(legal); self.assertIn("no hatch", reason)
        legal, reason, _ = check_action(State("A", False), "ZZ", s)
        self.assertFalse(legal); self.assertIn("unknown", reason)

    def test_core_is_collected_on_entry_and_kept(self):
        s = tiny()
        legal, _r, nxt = check_action(State("B", False), "C", s)
        self.assertTrue(legal); self.assertEqual(nxt, State("C", True))
        legal, _r, nxt = check_action(State("C", True), "B", s)
        self.assertEqual(nxt, State("B", True))

    def test_goal_needs_the_core(self):
        s = tiny()
        self.assertFalse(is_goal(State("E", False), s))
        self.assertTrue(is_goal(State("E", True), s))

    def test_invalid_scenarios_are_rejected(self):
        base = tiny().data
        with self.assertRaises(InvalidStationError):
            Station({**base, "hatches": [["A", "Z"]]})
        with self.assertRaises(InvalidStationError):
            Station({**base, "core": "A"})
        with self.assertRaises(InvalidStationError):
            Station({**base, "hatches": [["A", "B"], ["B", "A"]]})
        with self.assertRaises(InvalidStationError):
            Station(base, sealed=[["A", "E"]])
        with self.assertRaises(InvalidStationError):
            load_station("does_not_exist")

    def test_validate_state(self):
        s = tiny()
        validate_state(State("A", False), s)
        with self.assertRaises(ValueError):
            validate_state(State("Q", False), s)


class SearchTests(unittest.TestCase):
    def test_every_algorithm_solves_every_solvable_scenario_and_verifies(self):
        for key, optimal in (("kestrel", KESTREL_OPTIMAL), ("ring", RING_OPTIMAL)):
            station = load_station(key)
            for name, (_label, search) in ALGORITHMS.items():
                result = search(station)
                self.assertEqual(result.status, SOLVED, f"{name} on {key}")
                self.assertEqual(verify_solution(result, station), [], f"{name} on {key}")
                if name == "dfs":
                    self.assertGreaterEqual(result.cost, optimal)
                else:
                    self.assertEqual(result.cost, optimal, f"{name} on {key} must be optimal")

    def test_dfs_is_not_optimal_on_the_demo_vessels(self):
        self.assertGreater(ALGORITHMS["dfs"][1](load_station("kestrel")).cost, KESTREL_OPTIMAL)
        self.assertGreater(ALGORITHMS["dfs"][1](load_station("ring")).cost, RING_OPTIMAL)

    def test_astar_expands_less_than_bfs_and_ids_on_kestrel(self):
        s = load_station("kestrel")
        counts = {k: f(s).expanded for k, (_n, f) in ALGORITHMS.items()}
        self.assertLess(counts["astar"], counts["bfs"])
        self.assertLess(counts["bfs"], counts["ids"])

    def test_unreachable_core_gives_no_solution_for_all(self):
        s = load_station("kestrel_vault_sealed")
        self.assertFalse(s.route_exists())
        for name, (_label, search) in ALGORITHMS.items():
            result = search(s)
            self.assertEqual(result.status, NO_SOLUTION, name)
            self.assertEqual(result.states, [])
            self.assertEqual(verify_solution(result, s), [])

    def test_engine_unreachable_after_core(self):
        s = tiny(sealed=[["D", "E"], ["C", "E"]])
        for name, (_label, search) in ALGORITHMS.items():
            self.assertEqual(search(s).status, NO_SOLUTION, name)

    def test_visiting_the_engine_without_the_core_does_not_finish(self):
        s = tiny()
        result = ALGORITHMS["bfs"][1](s)
        self.assertEqual([st.node for st in result.states], ["A", "B", "C", "E"])
        self.assertTrue(result.states[-1].has_core)

    def test_expansion_budget_gives_cutoff(self):
        s = load_station("kestrel")
        for key in ("bfs", "dfs", "astar"):
            result = ALGORITHMS[key][1](s, max_expansions=3)
            self.assertEqual(result.status, CUTOFF, key)
            self.assertEqual(result.expanded, 3)

    def test_bfs_expansion_order_on_tiny_map(self):
        result = ALGORITHMS["bfs"][1](tiny())
        self.assertEqual([st.label() for st in result.expanded_states][:3], ["(A,F)", "(B,F)", "(C,T)"])

    def test_all_algorithms_agree_on_solvability_for_random_vessels(self):
        rng = random.Random(453)
        for _ in range(120):
            station = random_station(rng)
            statuses = {}
            costs = {}
            for name, (_label, search) in ALGORITHMS.items():
                result = search(station)
                statuses[name] = result.status
                costs[name] = result.cost
                self.assertEqual(verify_solution(result, station), [], name)
            self.assertEqual(len(set(statuses.values())), 1, statuses)
            truth = true_cost_to_goal(initial_state(station), station)
            if truth is None:
                self.assertEqual(statuses["bfs"], NO_SOLUTION)
            else:
                for name in ("bfs", "ids", "astar"):
                    self.assertEqual(costs[name], truth, (name, station.sealed))
                self.assertGreaterEqual(costs["dfs"], truth)

    def test_events_end_with_goal_or_failure_and_counters_never_decrease(self):
        s = load_station("kestrel")
        for key, (_name, make) in EVENT_SOURCES.items():
            gen = make(s)
            events = []
            try:
                while True:
                    events.append(next(gen))
            except StopIteration:
                pass
            self.assertIn(events[0].kind, ("init", "iteration_start"))
            self.assertIn(events[-1].kind, ("goal", "iteration_end"), key)
            expanded = [e.expanded for e in events]
            self.assertEqual(expanded, sorted(expanded), key)


class HeuristicTests(unittest.TestCase):
    def test_blueprint_values_on_kestrel(self):
        s = load_station("kestrel")
        self.assertEqual(heuristic(initial_state(s), s), 9)
        self.assertEqual(heuristic(State("VAULT", True), s), s.blueprint_dist("VAULT", "ENGC"))
        self.assertEqual(heuristic(State("ENGC", True), s), 0)

    def test_every_registered_heuristic_is_admissible_and_consistent_on_every_scenario(self):
        for key in list_scenarios():
            station = load_station(key)
            for hkey, (_label, fn, _desc) in HEURISTICS.items():
                audit = heuristic_audit(station, fn)
                self.assertEqual(audit["admissible_violations"], [], (key, hkey))
                self.assertEqual(audit["consistency_violations"], [], (key, hkey))
                self.assertTrue(audit["goal_h_is_zero"], (key, hkey))

    def test_blueprint_heuristic_stays_admissible_whatever_is_sealed(self):
        rng = random.Random(7)
        for _ in range(150):
            station = random_station(rng)
            audit = heuristic_audit(station)
            self.assertEqual(audit["admissible_violations"], [])
            self.assertEqual(audit["consistency_violations"], [])

    def test_astar_with_any_heuristic_is_optimal(self):
        for key, optimal in (("kestrel", KESTREL_OPTIMAL), ("ring", RING_OPTIMAL)):
            station = load_station(key)
            for hkey, (_l, fn, _d) in HEURISTICS.items():
                self.assertEqual(astar_search(station, heuristic_fn=fn).cost, optimal, (key, hkey))

    def test_better_heuristics_expand_no_more_states(self):
        s = load_station("kestrel")
        counts = {k: astar_search(s, heuristic_fn=fn).expanded for k, (_l, fn, _d) in HEURISTICS.items()}
        self.assertLessEqual(counts["blueprint"], counts["straight"])
        self.assertLessEqual(counts["straight"], counts["zero"])

    def test_state_space_never_exceeds_two_states_per_compartment(self):
        for key in list_scenarios():
            s = load_station(key)
            distance, _edges = reachable_states(s)
            self.assertLessEqual(len(distance), 2 * len(s.nodes))


if __name__ == "__main__":
    unittest.main()
