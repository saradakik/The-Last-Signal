"""API and serialisation tests: the browser console only ever sees what these return."""
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import server  # noqa: E402
from serialize import ALGORITHM_KEYS, compare_payload, run_events, run_payload  # noqa: E402
from station import load_station  # noqa: E402


class SerializeTests(unittest.TestCase):
    def test_payload_is_json_and_ends_with_a_verified_result(self):
        station = load_station("kestrel")
        for key in ALGORITHM_KEYS:
            payload = run_payload(station, key)
            json.dumps(payload)
            self.assertEqual(payload["result"]["status"], "SOLVED")
            self.assertEqual(payload["result"]["verification"], [])
            self.assertIn(payload["events"][0]["kind"], ("init", "iteration_start"))
            self.assertFalse(payload["truncated"])

    def test_tree_parents_are_expanded_states(self):
        station = load_station("kestrel")
        for key in ("bfs", "dfs", "astar", "ids"):
            events, _result, _t = run_events(station, key)
            seen = set()
            for e in events:
                if e["kind"] == "iteration_start":
                    seen.clear()
                if e["kind"] == "expand":
                    if e["parent"] is not None:
                        self.assertIn(tuple(e["parent"]), seen, f"{key} event {e['i']}")
                    seen.add(tuple(e["state"]))

    def test_event_budget_truncates(self):
        events, result, truncated = run_events(load_station("kestrel"), "ids", max_events=40)
        self.assertTrue(truncated)
        self.assertEqual(len(events), 40)
        self.assertIsNone(result)

    def test_compare_payload(self):
        data = compare_payload(load_station("ring"))
        costs = {r["key"]: r["cost"] for r in data["rows"]}
        self.assertEqual(costs["bfs"], costs["ids"])
        self.assertEqual(costs["bfs"], costs["astar"])
        self.assertGreater(costs["dfs"], costs["bfs"])
        self.assertTrue(all(h["admissible"] and h["consistent"] for h in data["heuristics"]))


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.make_server(port=18765)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close()

    def post(self, path, body):
        request = urllib.request.Request(self.base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read())

    def test_static_files_and_scenarios(self):
        with urllib.request.urlopen(self.base + "/") as r:
            self.assertIn("THE LAST SIGNAL", r.read().decode())
        for path in ("/style.css", "/js/app.js", "/js/stage.js", "/js/tree.js", "/js/palette.js"):
            with urllib.request.urlopen(self.base + path) as r:
                self.assertEqual(r.status, 200)
        with urllib.request.urlopen(self.base + "/api/scenarios") as r:
            data = json.loads(r.read())
        self.assertEqual([s["key"] for s in data["scenarios"]][0], "kestrel")
        self.assertEqual(data["algorithms"], ["bfs", "dfs", "ids", "astar"])

    def test_path_traversal_is_refused(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.base + "/..%2f..%2fserver.py")
        self.assertEqual(ctx.exception.code, 404)

    def test_run_with_custom_damage(self):
        base = self.post("/api/run", {"scenario": "kestrel", "algorithm": "bfs"})
        sealed = base["station"]["sealed"]
        longer = self.post("/api/run", {"scenario": "kestrel", "algorithm": "bfs", "sealed": sealed + [["COMM", "OBSV"], ["COMM", "HYDR"]]})
        self.assertNotEqual(base["result"]["cost"], longer["result"]["cost"]) if longer["result"]["status"] == "SOLVED" else None
        blocked = self.post("/api/run", {"scenario": "kestrel", "algorithm": "astar", "sealed": [["VAULT", "BRDG"], ["VAULT", "CREW"]]})
        self.assertEqual(blocked["result"]["status"], "NO SOLUTION")
        self.assertFalse(blocked["station"]["routeExists"])

    def test_bad_requests_return_400(self):
        for body in ({"scenario": "kestrel", "algorithm": "nope"},
                     {"scenario": "nope", "algorithm": "bfs"},
                     {"scenario": "kestrel", "algorithm": "bfs", "sealed": [["A", "B"]]},
                     {"scenario": "kestrel", "algorithm": "astar", "heuristic": "magic"}):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.post("/api/run", body)
            self.assertEqual(ctx.exception.code, 400, body)


if __name__ == "__main__":
    unittest.main()
