"""S3 arbitration tickets over claim_card_events.

No new table: ticket lifecycle is an append-only event stream. A ticket never
writes a claim decision; the existing claims decision path remains separate.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from services.claims import pg_read
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path

TICKET_ACTIONS = {
    "open": "pending",
    "reviewing": "reviewing",
    "accept_main": "accepted_main",
    "accept_side": "accepted_side",
    "reject_rerun": "rejected_rerun",
    "disputed": "disputed",
}
TRANSITIONS = {
    "pending": {"reviewing", "disputed"},
    "reviewing": {"accepted_main", "accepted_side", "rejected_rerun", "disputed"},
    "disputed": {"reviewing", "rejected_rerun"},
    "accepted_main": {"disputed"},
    "accepted_side": {"disputed"},
    "rejected_rerun": {"reviewing"},
}


def _event_id(claim_id: str, action: str, at: str) -> str:
    return "evt_" + hashlib.sha1(f"ticket:{claim_id}:{action}:{at}".encode()).hexdigest()[:12]


def state_from_events(events: list[dict[str, Any]]) -> str:
    state = "none"
    for event in events:
        action = str(event.get("action") or "")
        if not action.startswith("ticket:"):
            continue
        name = action.split(":", 1)[1]
        if name in TICKET_ACTIONS:
            state = TICKET_ACTIONS[name]
    return state


def requires_arbitration(supports: int, opposes: int, state: str) -> bool:
    """First accept attempt on conflicting evidence opens a ticket."""
    return supports > 0 and opposes > 0 and state == "none"


def arbitration_allows_accept(state: str) -> bool:
    """Only an untouched or resolved ticket may pass a formal gate."""
    return state in {"none", "accepted_main", "accepted_side"}


def can_transition(state: str, name: str) -> bool:
    if name == "open":
        return state == "none"
    target = TICKET_ACTIONS.get(name)
    return bool(target and target in TRANSITIONS.get(state, set()))


def get_ticket(claim_id: str) -> dict[str, Any]:
    with core_connection() as pg:
        set_search_path(pg, "claims")
        events = [
            dict(row)
            for row in pg.execute(
                "SELECT event_id,claim_id,action,actor,note,created_at FROM claims.claim_card_events "
                "WHERE claim_id=%s AND action LIKE 'ticket:%%' ORDER BY created_at, event_id",
                (claim_id,),
            ).fetchall()
        ]
    return {"claim_id": claim_id, "state": state_from_events(events), "events": events}


def transition(claim_id: str, name: str, *, actor: str, reason: str = "", apply: bool = False) -> dict[str, Any]:
    if name not in TICKET_ACTIONS:
        raise ValueError(f"unknown ticket action: {name}")
    if not pg_read.get_claim(claim_id):
        raise ValueError("claim not found")
    current = get_ticket(claim_id)
    if not can_transition(current["state"], name):
        raise ValueError(f"invalid transition: {current['state']} -> {TICKET_ACTIONS[name]}")
    at = datetime.now(timezone.utc).isoformat()
    event = {
        "event_id": _event_id(claim_id, name, at),
        "claim_id": claim_id,
        "action": f"ticket:{name}",
        "actor": actor or "unknown",
        "note": json.dumps({"reason": reason}, ensure_ascii=False),
        "created_at": at,
    }
    if apply:
        with core_connection() as pg:
            set_search_path(pg, "claims")
            pg.execute(
                "INSERT INTO claims.claim_card_events (event_id,claim_id,action,actor,note,created_at) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (event["event_id"], claim_id, event["action"], event["actor"], event["note"], event["created_at"]),
            )
            pg.commit()
    return {"ticket": event, "state": TICKET_ACTIONS[name], "applied": apply}


def list_tickets(limit: int = 100) -> list[dict[str, Any]]:
    with core_connection() as pg:
        set_search_path(pg, "claims")
        rows = [
            dict(row)
            for row in pg.execute(
                "SELECT claim_id,action,actor,note,created_at FROM claims.claim_card_events "
                "WHERE action LIKE 'ticket:%%' ORDER BY created_at, event_id"
            ).fetchall()
        ]
    by_claim: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_claim.setdefault(str(row["claim_id"]), []).append(row)
    result = [
        {"claim_id": claim_id, "state": state_from_events(events), "created_at": events[0]["created_at"], "updated_at": events[-1]["created_at"]}
        for claim_id, events in by_claim.items()
    ]
    return sorted(result, key=lambda item: item["updated_at"], reverse=True)[:limit]
