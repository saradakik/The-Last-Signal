"""Local web server for the mission console (standard library only).

  GET  /                 the console (web/index.html)
  GET  /api/scenarios    every vessel scenario
  POST /api/run          {scenario, sealed, algorithm, heuristic} -> every event of one search
  POST /api/compare      {scenario, sealed, heuristic}            -> measured results of all four

The searches run here, in Python, exactly as in algorithms/. The page only plays back the events.
"""
import json
import mimetypes
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from serialize import ALGORITHM_KEYS, compare_payload, run_payload
from heuristics import HEURISTICS
from station import InvalidStationError, list_scenarios, load_station

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


def build_station(body):
    station = load_station(body.get("scenario", "kestrel"))
    sealed = body.get("sealed")
    return station if sealed is None else station.with_sealed(sealed)


def api_scenarios():
    stations = [load_station(k) for k in list_scenarios()]
    return {
        "scenarios": [s.to_dict() for s in stations],
        "algorithms": list(ALGORITHM_KEYS),
        "heuristics": [{"key": k, "label": v[0], "description": v[2]} for k, v in HEURISTICS.items()],
    }


def api_run(body):
    key = body.get("algorithm")
    if key not in ALGORITHM_KEYS:
        raise ValueError(f"unknown algorithm {key!r}")
    station = build_station(body)
    payload = run_payload(station, key, body.get("heuristic", "blueprint"))
    payload["station"] = station.to_dict()
    return payload


def api_compare(body):
    station = build_station(body)
    return compare_payload(station, body.get("heuristic", "blueprint"))


class Handler(BaseHTTPRequestHandler):
    server_version = "LastSignal/2"

    def log_message(self, fmt, *args):  # keep the terminal quiet
        pass

    def _send(self, status, payload, content_type="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/scenarios":
            return self._send(200, api_scenarios())
        if path in ("/", ""):
            path = "/index.html"
        full = os.path.normpath(os.path.join(WEB_DIR, path.lstrip("/")))
        if not full.startswith(WEB_DIR) or not os.path.isfile(full):
            return self._send(404, {"error": "not found"})
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        with open(full, "rb") as handle:
            self._send(200, handle.read(), ctype)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            if path == "/api/run":
                return self._send(200, api_run(body))
            if path == "/api/compare":
                return self._send(200, api_compare(body))
            return self._send(404, {"error": "not found"})
        except (InvalidStationError, ValueError, KeyError, TypeError) as error:
            return self._send(400, {"error": str(error)})


def make_server(host="127.0.0.1", port=8765):
    """Bind the first free port at or above `port`."""
    for candidate in range(port, port + 40):
        try:
            return ThreadingHTTPServer((host, candidate), Handler)
        except OSError:
            continue
    raise OSError("no free port found")


def serve(host="127.0.0.1", port=8765, open_browser=True):
    httpd = make_server(host, port)
    url = f"http://{host}:{httpd.server_address[1]}/"
    print(f"THE LAST SIGNAL console running at {url}   (Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nconsole stopped")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(serve())
