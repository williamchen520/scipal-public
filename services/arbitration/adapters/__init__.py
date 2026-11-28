"""Adapters that map domain systems into arbitration contracts."""
from __future__ import annotations

from services.arbitration.adapters.claims import (
    dual_read_claim,
    legacy_positions,
    legacy_ticket_events,
    legacy_ticket_state,
    state_from_events,
)

__all__ = [
    "dual_read_claim",
    "legacy_positions",
    "legacy_ticket_events",
    "legacy_ticket_state",
    "state_from_events",
]
