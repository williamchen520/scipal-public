"""Single source of truth for HITL arbitration transitions."""

from __future__ import annotations

TRANSITIONS: dict[str, set[str]] = {
    "none": {"pending"},
    "pending": {"reviewing", "disputed"},
    "reviewing": {"accepted_main", "accepted_side", "rejected_rerun", "disputed"},
    "disputed": {"reviewing", "rejected_rerun"},
    "accepted_main": {"disputed"},
    "accepted_side": {"disputed"},
    "rejected_rerun": {"reviewing"},
}

ACTION_TARGET: dict[str, str] = {
    "open": "pending",
    "reviewing": "reviewing",
    "accept_main": "accepted_main",
    "accept_side": "accepted_side",
    "reject_rerun": "rejected_rerun",
    "disputed": "disputed",
}
