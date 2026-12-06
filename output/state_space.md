## State-space summary (reachable from the initial state)

- Compartments: 17 (so at most 34 states)
- Reachable states: 33
- Legal transitions: 86
- Goal states reachable: 1

| Depth (moves from initial state) | States at this depth |
| --- | --- |
| 0 | 1 |
| 1 | 3 |
| 2 | 3 |
| 3 | 4 |
| 4 | 3 |
| 5 | 4 |
| 6 | 4 |
| 7 | 2 |
| 8 | 2 |
| 9 | 4 |
| 10 | 2 |
| 11 | 1 |

## Heuristic audit (every reachable state)

| Heuristic | Admissible | Consistent |
| --- | --- | --- |
| Blueprint (relaxed plan) | yes | yes |
| Straight-line | yes | yes |
| None (h = 0) | yes | yes |

## h(n) against the exact remaining cost h*(n)

| State | h | h* | gap |
| --- | --- | --- | --- |
| (BRDG,F) | 7 | 8 | 1 |
| (OBSV,F) | 8 | 9 | 1 |
| (CREW,F) | 7 | 8 | 1 |
| (GALY,F) | 8 | 9 | 1 |
| (MEDB,F) | 8 | 9 | 1 |
| (HUB,F) | 9 | 10 | 1 |
| (COMM,F) | 9 | 10 | 1 |
| (MAINT,F) | 9 | 11 | 2 |
| (COOL,F) | 10 | 12 | 2 |
| (HYDR,F) | 10 | 11 | 1 |
| (LAB,F) | 11 | 12 | 1 |
| (CARG,F) | 11 | 12 | 1 |
| (FUEL,F) | 10 | 12 | 2 |
| (TRSS,F) | 12 | 13 | 1 |
| (GIMB,F) | 11 | 13 | 2 |
| (ENGC,F) | 12 | 14 | 2 |
| (VAULT,T) | 6 | 7 | 1 |
| (BRDG,T) | 6 | 6 | 0 |
| (OBSV,T) | 5 | 5 | 0 |
| (CREW,T) | 5 | 7 | 2 |
| (GALY,T) | 5 | 6 | 1 |
| (MEDB,T) | 4 | 6 | 2 |
| (HUB,T) | 4 | 5 | 1 |
| (COMM,T) | 4 | 4 | 0 |
| (MAINT,T) | 3 | 6 | 3 |
| (COOL,T) | 3 | 7 | 4 |
| (HYDR,T) | 3 | 3 | 0 |
| (LAB,T) | 2 | 2 | 0 |
| (CARG,T) | 2 | 2 | 0 |
| (FUEL,T) | 2 | 7 | 5 |
| (TRSS,T) | 1 | 1 | 0 |
| (GIMB,T) | 1 | 1 | 0 |
| (ENGC,T) | 0 | 0 | 0 |
