"""The four search algorithms and two registries.

ALGORITHMS      key -> (display name, run-to-end function). Used by main.py and the tests.
EVENT_SOURCES   key -> (display name, generator function). Used by the simulation controller,
                which advances the search one event at a time.
"""
from algorithms.astar import astar_events, astar_search
from algorithms.bfs import bfs_events, bfs_search
from algorithms.dfs import dfs_events, dfs_search
from algorithms.ids import ids_events, ids_search

# key -> (display name, function). Order is the order of the report and of the output.
ALGORITHMS = {
    "bfs": ("BFS", bfs_search),
    "dfs": ("DFS", dfs_search),
    "ids": ("IDS", ids_search),
    "astar": ("A*", astar_search),
}

EVENT_SOURCES = {
    "bfs": ("BFS", bfs_events),
    "dfs": ("DFS", dfs_events),
    "ids": ("IDS", ids_events),
    "astar": ("A*", astar_events),
}
