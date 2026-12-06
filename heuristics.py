"""Heuristic functions for A* (the only informed algorithm).

All heuristics take (state, station) and estimate the number of moves still
needed. Phase 1 (no core yet) must visit the core vault and then the engine
control room; phase 2 (core carried) only needs the engine control room.

BLUEPRINT (default)   relaxed-problem heuristic
    d(a, b) = hops between two compartments on the INTACT ship plan.
    h(n) = d(node, core) + d(core, engine)   without the core
    h(n) = d(node, engine)                   with the core
  Admissible: sealing a hatch only removes routes, so the real route on the
  damaged ship is never shorter than the same route on the intact plan.
  Consistent: one move changes each d(.,.) by at most 1, and picking up the
  core removes exactly the term d(node, core), which is 1 for a neighbour of
  the vault. The gap between h and the true cost is the damage the drone
  cannot see on the blueprint.

STRAIGHT-LINE         geometric heuristic
    h(n) = ceil(distance(node, target) / longest_hatch), summed over the same legs.
  Admissible and consistent because one hop spans at most the longest hatch.
  Much weaker than BLUEPRINT: it ignores the topology of the ship.

ZERO                  h(n) = 0 (A* degenerates to uniform-cost search)
"""
import math


def _legs(state, station, leg):
    if state.has_core:
        return leg(state.node, station.engine)
    return leg(state.node, station.core) + leg(station.core, station.engine)


def heuristic(state, station):
    """BLUEPRINT heuristic (the default one)."""
    return _legs(state, station, station.blueprint_dist)


def straight_line(state, station):
    def leg(a, b):
        return math.ceil(station.length(a, b) / station.longest_hatch - 1e-9)
    return _legs(state, station, leg)


def zero(state, station):
    return 0


HEURISTICS = {
    "blueprint": ("Blueprint (relaxed plan)", heuristic,
                  "Hop distance on the intact ship plan, ignoring sealed hatches."),
    "straight": ("Straight-line", straight_line,
                 "Geometric distance divided by the longest hatch. Weak but admissible."),
    "zero": ("None (h = 0)", zero, "No guidance: A* becomes uniform-cost search."),
}
