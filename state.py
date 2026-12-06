"""State representation, legal actions and the successor function.

A state is the pair (node, has_core):
  node      -- the compartment the drone is in (see station.py)
  has_core  -- True once the drone has entered the core vault compartment

Two states are equal if and only if both components are equal. State is a
tuple, so it is hashable and is used directly as a dictionary key / set member.

An action is "go through the hatch to compartment X", written as the id of X.
Legal when a hatch exists, it is not sealed, and the drone is at its other end.
"""
from typing import NamedTuple

STEP_COST = 1  # every hatch transit costs 1


class State(NamedTuple):
    node: str
    has_core: bool

    @property
    def cell(self):
        return self.node

    def label(self):
        """Compact label used in traces and logs, e.g. (HUB,T)."""
        return f"({self.node},{'T' if self.has_core else 'F'})"


def initial_state(station):
    """The drone starts in the maintenance bay without the core."""
    return State(station.start, False)


def validate_state(state, station):
    """Raise ValueError if a supplied start state names a compartment that does not exist."""
    if state.node not in station.info:
        raise ValueError(f"state {state.label()} names an unknown compartment")
    return state


def is_goal(state, station):
    """Goal test: in the engine control room AND carrying the core."""
    return state.has_core and state.node == station.engine


def check_action(state, action, station):
    """Apply one action and report whether it is legal.

    Returns (legal, reason, next_state); next_state is None when illegal.
    Preconditions, checked in order: the target exists, a hatch joins the two
    compartments, the hatch is not sealed. Effect when legal: the drone moves,
    and has_core becomes True if the new compartment is the core vault.
    """
    if action not in station.info:
        return False, f"unknown compartment {action}", None
    if not station.has_hatch(state.node, action):
        return False, f"no hatch between {state.node} and {action}", None
    if station.is_sealed(state.node, action):
        return False, f"hatch {state.node}-{action} is sealed", None
    has_core = state.has_core or action == station.core
    return True, "legal", State(action, has_core)


def successors(state, station):
    """All legal successors as (action, next_state, cost), in the station's clockwise hatch order."""
    result = []
    for action in station.neighbors(state.node):
        legal, _reason, next_state = check_action(state, action, station)
        if legal:
            result.append((action, next_state, STEP_COST))
    return result
