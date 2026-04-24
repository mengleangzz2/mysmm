"""
state.py — In-memory conversation state machine.

Each user has exactly one active state dict:
    { "step": "some_step_name", ...extra_data }

Thread-safe for CPython (GIL protects individual dict ops).
"""

from typing import Dict

# uid → state dict
_states: Dict[int, Dict] = {}

# uid → True while a deposit poll is running for that user
active_deposits: Dict[int, bool] = {}


def set_state(uid: int, _step: str, **data) -> None:
    """Set the current step and any associated data.

    The leading underscore on _step prevents collision if callers
    spread **state_dict (which contains a 'step' key) into kwargs.
    """
    data.pop("step", None)          # remove if accidentally included
    _states[uid] = {"step": _step, **data}


def get_state(uid: int) -> Dict:
    """Return the current state dict (empty dict if no state)."""
    return _states.get(uid, {})


def clear_state(uid: int) -> None:
    """Remove all state for a user."""
    _states.pop(uid, None)
