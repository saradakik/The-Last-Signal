"""THE LAST SIGNAL: command-line runner (traces and tables for the report, no browser needed).

  python cli.py                              all four algorithms on the ISV Kestrel scenario
  python cli.py --scenario ring              another scenario (see scenarios/)
  python cli.py --algorithm astar --trace    one algorithm with its step-by-step trace
  python cli.py --heuristic straight         A* with another heuristic
  python cli.py --export output              write traces, tables and the state-space audit to ./output
"""
import argparse
import os
import statistics
import sys
import time

from algorithms import ALGORITHMS
from algorithms.common import TRACE_COLUMNS, format_trace_table, verify_solution
from analysis import audit_all_heuristics, heuristic_audit, layer_table
from heuristics import HEURISTICS
from station import InvalidStationError, list_scenarios, load_station

IDS_COLUMNS = ("Depth limit", "Expansions (depth:state, in order)", "Expanded", "Generated", "Outcome")


def run_algorithm(key, station, heuristic_key="blueprint", repeat=5, want_trace=False):
    """Run one algorithm `repeat` times. The first run records the trace; the reported time is the median."""
    _name, search = ALGORITHMS[key]
    kwargs = {"heuristic_fn": HEURISTICS[heuristic_key][1]} if key == "astar" else {}
    timings, first = [], None
    for run in range(max(1, repeat)):
        trace = [] if (run == 0 and want_trace) else None
        began = time.perf_counter()
        result = search(station, trace=trace, **kwargs)
        timings.append((time.perf_counter() - began) * 1000.0)
        if run == 0:
            first = result
    first.elapsed_ms = statistics.median(timings)
    return first


def format_result(result, station, problems):
    lines = ["=" * 76, f"ALGORITHM : {result.algorithm}",
             f"Vessel    : {station.name} ({len(station.nodes)} compartments, {len(station.hatches)} hatches, {len(station.sealed)} sealed)",
             f"Initial   : {result.start.label()}  drone in {station.info[result.start.node]['name']}, core carried: {result.start.has_core}",
             f"Goal      : drone in {station.info[station.engine]['name']} ({station.engine}) AND core carried (T)",
             f"Status    : {result.status}"]
    if result.solved:
        lines.append("Route     : " + " -> ".join(s.label() for s in result.states))
        lines.append(f"Hatches   : {', '.join(result.actions)}  ({len(result.actions)} moves)")
        lines.append(f"Route cost: {result.cost}")
    lines += [f"Expanded nodes      : {result.expanded}", f"Generated successors: {result.generated}",
              f"Time (median)       : {result.elapsed_ms:.3f} ms"]
    if problems:
        lines.append("Verification: FAILED")
        lines += [f"  - {p}" for p in problems]
    else:
        lines.append("Verification: PASSED (legal unsealed hatches only, goal test passed, core kept, cost = moves)")
    if "iterations" in result.notes:
        lines.append("Iterations  : " + "; ".join(f"limit {i['limit']}: {i['outcome']} ({i['expanded']} expanded)"
                                                   for i in result.notes["iterations"]))
    if result.solved:
        lines += ["", "Compartment listing (* on route, , expanded):",
                  station.render([s.node for s in result.states], [s.node for s in result.expanded_states])]
    return "\n".join(lines)


def comparison_table(rows):
    lines = ["| Algorithm | Status | Moves | Route cost | Expanded nodes | Generated successors | Time, median (ms) | Verification |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for result, problems in rows:
        moves = str(len(result.actions)) if result.solved else "-"
        cost = str(result.cost) if result.solved else "-"
        lines.append(f"| {result.algorithm} | {result.status} | {moves} | {cost} | {result.expanded} | {result.generated} "
                     f"| {result.elapsed_ms:.3f} | {'PASSED' if not problems else 'FAILED'} |")
    return "\n".join(lines)


def trace_markdown(key, result):
    return format_trace_table(result.trace, IDS_COLUMNS if key == "ids" else TRACE_COLUMNS)


def write_exports(directory, station, rows, heuristic_key):
    os.makedirs(directory, exist_ok=True)
    files = {}
    for key, (result, _problems) in zip(ALGORITHMS, rows):
        path = os.path.join(directory, f"trace_{key}.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(f"# {result.algorithm} trace on {station.name}\n\n")
            handle.write(f"Status: {result.status}. Expanded: {result.expanded}. Generated: {result.generated}.\n\n")
            handle.write(trace_markdown(key, result) + "\n")
        files[f"trace_{key}"] = path
    path = os.path.join(directory, "run_output.txt")
    with open(path, "w", encoding="utf-8") as handle:
        for result, problems in rows:
            handle.write(format_result(result, station, problems) + "\n\n")
    files["run_output"] = path
    path = os.path.join(directory, "results_table.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(comparison_table(rows) + "\n")
    files["results_table"] = path

    audit = heuristic_audit(station, HEURISTICS[heuristic_key][1])
    path = os.path.join(directory, "state_space.md")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("## State-space summary (reachable from the initial state)\n\n")
        handle.write(f"- Compartments: {len(station.nodes)} (so at most {2 * len(station.nodes)} states)\n")
        handle.write(f"- Reachable states: {audit['states']}\n- Legal transitions: {audit['edges']}\n- Goal states reachable: {audit['goal_states']}\n\n")
        handle.write("| Depth (moves from initial state) | States at this depth |\n| --- | --- |\n")
        layers = layer_table(audit["distance"])
        for depth, count in layers:
            handle.write(f"| {depth} | {count} |\n")
        handle.write("\n## Heuristic audit (every reachable state)\n\n| Heuristic | Admissible | Consistent |\n| --- | --- | --- |\n")
        for row in audit_all_heuristics(station):
            handle.write(f"| {row['label']} | {'yes' if row['admissible'] else 'NO'} | {'yes' if row['consistent'] else 'NO'} |\n")
        handle.write("\n## h(n) against the exact remaining cost h*(n)\n\n| State | h | h* | gap |\n| --- | --- | --- | --- |\n")
        for state in sorted(audit["distance"], key=lambda s: (s.has_core, station.index[s.node])):
            exact = audit["true_cost"][state]
            h_value = HEURISTICS[heuristic_key][1](state, station)
            handle.write(f"| {state.label()} | {h_value} | {exact if exact is not None else '-'} | {exact - h_value if exact is not None else '-'} |\n")
    files["state_space"] = path
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description="THE LAST SIGNAL: BFS, DFS, IDS and A* on a damaged vessel.")
    parser.add_argument("--scenario", default="kestrel", help=f"scenario key or file ({', '.join(list_scenarios())})")
    parser.add_argument("--algorithm", choices=["all", *ALGORITHMS], default="all")
    parser.add_argument("--heuristic", choices=list(HEURISTICS), default="blueprint")
    parser.add_argument("--trace", action="store_true", help="print the step-by-step trace tables")
    parser.add_argument("--repeat", type=int, default=7, help="timing runs per algorithm (default 7)")
    parser.add_argument("--export", metavar="DIR", help="write traces and tables for all four algorithms to DIR")
    args = parser.parse_args(argv)
    try:
        station = load_station(args.scenario)
    except InvalidStationError as error:
        print(f"INVALID SCENARIO: {error}", file=sys.stderr)
        return 2

    keys = list(ALGORITHMS) if (args.algorithm == "all" or args.export) else [args.algorithm]
    rows = []
    for key in keys:
        result = run_algorithm(key, station, args.heuristic, args.repeat, want_trace=args.trace or bool(args.export))
        problems = verify_solution(result, station)
        rows.append((result, problems))
        if args.algorithm in ("all", key):
            print(format_result(result, station, problems))
            if args.trace:
                print("\nTrace:\n" + trace_markdown(key, result))
            print()
    print("COMPARISON")
    print(comparison_table(rows))
    if args.export:
        print("Exported:")
        for name, path in write_exports(args.export, station, rows, args.heuristic).items():
            print(f"  {name}: {path}")
    return 0 if all(not problems for _r, problems in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
