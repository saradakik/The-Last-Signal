"""The vessel: a graph of pressurised compartments joined by hatches.

The drone does not move on a grid. It moves between compartments through
hatches, one hatch per move (cost 1). A compartment is a node; a hatch is an
undirected edge. Some hatches are SEALED (hull breach, fire doors, pressure
lock-out) and cannot be used, but they still exist on the blueprint.

Why the blueprint matters
-------------------------
`blueprint_dist` is the hop distance on the intact ship plan (every hatch open).
Sealing a hatch can only remove routes, so a real route is never shorter than
the blueprint distance. heuristics.py builds its admissible heuristic from this.

Successor order (the ONE order every algorithm uses)
----------------------------------------------------
Hatches leaving a compartment are tried clockwise on the schematic, starting
from "up" (12 o'clock). The order only depends on the compartment coordinates
in the scenario file, so every run is deterministic and traces are repeatable.
"""
import json
import math
import os
from collections import deque

COMPARTMENT_KINDS = ("room", "hub", "airlock", "dock", "reactor", "engine", "bridge", "lab", "cargo", "vault")


class InvalidStationError(ValueError):
    """Raised when a scenario file does not describe a valid vessel."""


def _bearing(a, b):
    """Clockwise angle in degrees from 12 o'clock to the direction a -> b (screen coordinates)."""
    angle = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) + 90.0
    return round(angle % 360.0, 6)


def hatch_key(a, b):
    """Canonical (order-independent) identifier of the hatch between two compartments."""
    return tuple(sorted((a, b)))


class Station:
    """An immutable vessel layout plus the positions of the start, the core and the engine."""

    def __init__(self, data, sealed=None):
        comps = data.get("compartments") or []
        if len(comps) < 3:
            raise InvalidStationError("a vessel needs at least three compartments")

        self.key = data.get("key", "custom")
        self.name = data.get("title", self.key)
        self.data = data
        self.nodes = []
        self.info = {}
        self.pos = {}
        for comp in comps:
            cid = comp["id"]
            if cid in self.info:
                raise InvalidStationError(f"duplicate compartment id {cid!r}")
            self.nodes.append(cid)
            self.info[cid] = dict(comp)
            self.pos[cid] = (float(comp["x"]), float(comp["y"]))
        self.index = {cid: i for i, cid in enumerate(self.nodes)}

        self.hatches = []
        seen = set()
        for pair in data.get("hatches") or []:
            a, b = pair[0], pair[1]
            if a not in self.info or b not in self.info:
                raise InvalidStationError(f"hatch {a}-{b} refers to an unknown compartment")
            if a == b:
                raise InvalidStationError(f"hatch {a}-{b} joins a compartment to itself")
            k = hatch_key(a, b)
            if k in seen:
                raise InvalidStationError(f"hatch {a}-{b} is declared twice")
            seen.add(k)
            self.hatches.append(k)

        base_sealed = data.get("sealed", []) if sealed is None else sealed
        self.sealed = set()
        for pair in base_sealed:
            k = hatch_key(pair[0], pair[1])
            if k not in seen:
                raise InvalidStationError(f"cannot seal {pair[0]}-{pair[1]}: no such hatch")
            self.sealed.add(k)

        for role in ("start", "core", "engine"):
            if data.get(role) not in self.info:
                raise InvalidStationError(f"'{role}' must name an existing compartment")
        if len({data["start"], data["core"], data["engine"]}) != 3:
            raise InvalidStationError("start, core and engine must be three different compartments")
        self.start = data["start"]
        self.core = data["core"]
        self.engine = data["engine"]
        self.control = self.engine  # the search messages call the goal compartment "control room"

        # Neighbour lists in the fixed clockwise order, for the intact plan and for the damaged ship.
        self._blueprint_adj = {n: [] for n in self.nodes}
        for a, b in self.hatches:
            self._blueprint_adj[a].append(b)
            self._blueprint_adj[b].append(a)
        for n in self.nodes:
            self._blueprint_adj[n].sort(key=lambda m: (_bearing(self.pos[n], self.pos[m]), self.index[m]))
        self._open_adj = {n: [m for m in self._blueprint_adj[n] if hatch_key(n, m) not in self.sealed]
                          for n in self.nodes}

        self._blueprint_dist = {n: self._bfs(n) for n in self.nodes}
        self.longest_hatch = max((self.length(a, b) for a, b in self.hatches), default=1.0)

        # ids.py caps its depth at 2 * station.height * station.width. A route with no repeated
        # state has fewer than 2 * (number of compartments) moves, so these two numbers are chosen
        # to make that product exactly 2 * (number of compartments).
        self.height = len(self.nodes)
        self.width = 1

    # -- geometry ---------------------------------------------------------------------------
    def length(self, a, b):
        (ax, ay), (bx, by) = self.pos[a], self.pos[b]
        return math.hypot(ax - bx, ay - by)

    # -- graph queries ----------------------------------------------------------------------
    def _bfs(self, source):
        dist = {source: 0}
        queue = deque([source])
        while queue:
            node = queue.popleft()
            for nxt in self._blueprint_adj[node]:
                if nxt not in dist:
                    dist[nxt] = dist[node] + 1
                    queue.append(nxt)
        return dist

    def blueprint_dist(self, a, b):
        """Hops between two compartments on the intact plan (None if the plan itself is disconnected)."""
        return self._blueprint_dist[a].get(b)

    def has_hatch(self, a, b):
        return hatch_key(a, b) in self._hatch_set()

    def _hatch_set(self):
        cache = getattr(self, "_hatch_cache", None)
        if cache is None:
            cache = self._hatch_cache = set(self.hatches)
        return cache

    def is_sealed(self, a, b):
        return hatch_key(a, b) in self.sealed

    def neighbors(self, node):
        """Compartments reachable through an UNSEALED hatch, in the fixed clockwise order."""
        return self._open_adj[node]

    def with_sealed(self, sealed):
        """A copy of this vessel with a different set of sealed hatches."""
        return Station(self.data, sealed=[list(p) for p in sealed])

    def sealed_list(self):
        return sorted(list(k) for k in self.sealed)

    def route_exists(self):
        """True when a plain walk start -> core -> engine exists on the damaged ship."""
        def reach(src):
            seen = {src}
            queue = deque([src])
            while queue:
                n = queue.popleft()
                for m in self._open_adj[n]:
                    if m not in seen:
                        seen.add(m)
                        queue.append(m)
            return seen
        from_start = reach(self.start)
        return self.core in from_start and self.engine in reach(self.core)

    def render(self, path_nodes=(), explored_nodes=()):
        """A plain-text listing used by the command-line report."""
        path_set, explored_set = set(path_nodes), set(explored_nodes)
        lines = []
        for n in self.nodes:
            tag = {self.start: "START", self.core: "CORE", self.engine: "ENGINE"}.get(n, "")
            mark = "*" if n in path_set else ("," if n in explored_set else " ")
            ports = []
            for m in self._blueprint_adj[n]:
                ports.append(f"{m}{'(sealed)' if self.is_sealed(n, m) else ''}")
            lines.append(f"{mark} {n:<6} {self.info[n]['name']:<22} {tag:<7} -> {', '.join(ports)}")
        return "\n".join(lines)

    # -- serialisation for the browser console ---------------------------------------------
    def to_dict(self):
        return {
            "key": self.key,
            "title": self.name,
            "ship": self.data.get("ship", ""),
            "briefing": self.data.get("briefing", ""),
            "hull": self.data.get("hull", "frigate"),
            "view": self.data.get("view", [1000, 520]),
            "compartments": [dict(self.info[n]) for n in self.nodes],
            "hatches": [list(h) for h in self.hatches],
            "sealed": self.sealed_list(),
            "start": self.start, "core": self.core, "engine": self.engine,
            "routeExists": self.route_exists(),
        }


def load_station(path_or_key, scenarios_dir=None):
    """Load a scenario by file path or by key (file name without .json). Supports "base" inheritance."""
    scenarios_dir = scenarios_dir or SCENARIO_DIR
    path = path_or_key if os.path.isfile(path_or_key) else os.path.join(scenarios_dir, f"{path_or_key}.json")
    if not os.path.isfile(path):
        raise InvalidStationError(f"scenario not found: {path_or_key}")
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    if "base" in data:
        with open(os.path.join(scenarios_dir, f"{data['base']}.json"), encoding="utf-8") as handle:
            merged = json.load(handle)
        merged.update({k: v for k, v in data.items() if k != "base"})
        data = merged
    data.setdefault("key", os.path.splitext(os.path.basename(path))[0])
    return Station(data)


def list_scenarios(scenarios_dir=None):
    scenarios_dir = scenarios_dir or SCENARIO_DIR
    keys = sorted(f[:-5] for f in os.listdir(scenarios_dir) if f.endswith(".json"))
    order = {"kestrel": 0, "ring": 1, "kestrel_vault_sealed": 2}
    keys.sort(key=lambda k: (order.get(k, 9), k))
    return keys


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCENARIO_DIR = os.path.join(BASE_DIR, "scenarios")
