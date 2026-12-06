# THE LAST SIGNAL · Damage-Control Route Planner

Traditional-AI search project: a maintenance drone aboard a crippled spacecraft must **fetch the spare fusion core** from the core vault and **install it in the engine control room** to restart the main engine. Four uninformed and informed searches solve it: **BFS, DFS, IDS and A\***.

The searches are plain Python (standard library only). The mission console is a browser page served by a tiny local Python server, so there is nothing to install.

![A* solving the ISV Kestrel scenario](docs/screenshots/03_astar_solved.png)

## Run

```
python run.py          # starts the server and opens the console
python run.py --no-browser --port 9000
python cli.py --export output      # traces + tables for the report
python -m unittest discover -s tests -v
```

## The problem

| | |
| --- | --- |
| **World** | A vessel is a graph: *compartments* (nodes, with a position on the schematic) joined by *hatches* (undirected edges). A hatch can be **sealed** (breach, fire door, lock-out); sealed hatches cannot be used. |
| **State** | `(compartment, has_core)`. `has_core` becomes true on entering the core vault and never goes back. At most 2 × (number of compartments) states. |
| **Action** | Go through one unsealed hatch to a neighbouring compartment. Cost 1. |
| **Successor order** | Hatches are tried clockwise on the schematic starting at 12 o'clock, so every run (and every trace) is deterministic. |
| **Goal** | In the *Engine Control Room* **and** carrying the core. Reaching the engine without the core is not a goal. |

### Heuristic for A\*

`blueprint` (default) is a **relaxed-problem** heuristic: the drone knows the *intact* ship plan but not which hatches are sealed.
`h(n) = d(node, core) + d(core, engine)` before the core is picked up, `d(node, engine)` after, where `d` is the hop distance on the intact plan.
Sealing hatches only removes routes, so `h` never overestimates (admissible), and one move changes each distance by at most 1 (consistent). The gap between `h` and the true cost is exactly the damage the plan does not show.
Two more heuristics can be picked in the console to compare: `straight` (geometric distance ÷ longest hatch, weak but admissible) and `zero` (A\* becomes uniform-cost search). `analysis.py` audits all of them on every reachable state, and the tests run that audit on every scenario and on hundreds of random vessels.

## Scenarios (`scenarios/*.json`)

| Key | What it shows |
| --- | --- |
| `kestrel` | Long survey frigate. Core is in the bow, drone starts amidships, engine is aft: the drone must go forward, then cross the whole ship. DFS wanders (cost 14 vs optimal 11). |
| `ring` | Ring habitat with spokes. Many cycles: repeated-state handling matters, DFS is 22 hatches against an optimum of 13. |
| `kestrel_vault_sealed` | Both vault hatches sealed: no plan exists. Every algorithm must exhaust the state space and report NO SOLUTION. |

Add your own by copying a JSON file (`compartments`, `hatches`, `sealed`, `start`, `core`, `engine`); a scenario may also use `"base": "kestrel"` and override fields.

## Using the console

| Control | What it does |
| --- | --- |
| Play / Pause · Step · Step back | Plays the search one event at a time. Because the whole event list comes from Python in one request, you can also step **backwards** and drag the timeline. |
| Finish | Jumps to the end of the search. |
| Speed | 1500 ms (very slow) to 40 ms (very fast), changeable while playing. |
| Algorithm / Heuristic | BFS, DFS, IDS, A\* (keys 1–4). Changing it resets the run. |
| Damage control (D) | Click a hatch to seal or reopen it. A warning appears when no plan can exist. Restore returns to the scenario's own damage. |
| Execute plan (E) | After a successful search, the drone flies the route, picks up the core and the engine ignites. |
| Compare all four (C) | Runs all four searches (median of 7 timed runs) and audits the heuristics. |

Keyboard: `Space` play/pause, `←`/`→` step, `R` reset, `C` compare, `D` damage control, `E` execute, `1`–`4` algorithm.

### Reading the schematic

* Compartment colour: white = expanding now, amber = in the frontier (for IDS: on the active recursion path), steel = expanded, mint = final route, red dashed = sealed hatch.
* The two dots on each compartment are the two states that share it: **top = visited empty-handed, bottom = visited carrying the core.**
* `#n` above a compartment is the order of its first expansion; `f…` (A\*) is the best f-value waiting there.
* The **search tree** (bottom left) draws one node per expansion by depth; the **frontier panel** shows the queue, stack, OPEN list or recursion path exactly as the algorithm holds it.

## Project layout

| Path | Purpose |
| --- | --- |
| `algorithms/` | **BFS, DFS, IDS, A\*** as event generators, plus `common.py` (result type, independent route verifier) and `events.py`. Unchanged from the first version of the project. |
| `station.py`, `state.py`, `heuristics.py` | The world: graph model, state / successor function / goal test, heuristics. |
| `analysis.py` | Brute-force state-space and heuristic audit (not used by the searches). |
| `serialize.py`, `server.py`, `run.py` | Turn search events into JSON; the local web server; the launcher. |
| `web/` | The console: `js/stage.js` (schematic renderer), `js/tree.js` (search tree), `js/app.js` (playback and panels). |
| `cli.py` | Command-line runs, traces, tables, exports. |
| `scenarios/` | Vessel definitions. |
| `tests/` | 33 tests: model, searches (incl. random-vessel cross-checks), heuristics, event/serialisation, HTTP API. |

The search code does not know about the browser and the browser contains no search logic: it only plays back the events the Python generators produced.
