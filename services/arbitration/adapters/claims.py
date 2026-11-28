"""Claims-side adapters for independent arbitration.

This module is outside the arbitration core; it may read claims tables and
the legacy ticket event stream. Core contracts stay provider-agnostic.
"""
from __future__ import annotations

import hashlib
from typing import Any

from services.arbitration.contracts import EvidencePosition
from services.arbitration.store import PostgresArbitrationStore
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.evidence.ref import EvidenceRef

TICKET_STATE = {
    "open": "pending",
    "reviewing": "reviewing",
    "accept_main": "accepted_main",
    "accept_side": "accepted_side",
    "reject_rerun": "rejected_rerun",
    "disputed": "disputed",
}


def _event_id(claim_id: str, action: str, created_at: str) -> str:
    return "legacy_" + hashlib.sha1(f"{claim_id}:{action}:{created_at}".encode()).hexdigest()[:20]


def legacy_ticket_events(claim_id: str) -> list[dict[str, Any]]:
    with core_connection() as pg:
        set_search_path(pg, "claims")
        rows = pg.execute(
            "SELECT event_id,claim_id,action,actor,note,created_at "
            "FROM claims.claim_card_events "
            "WHERE claim_id=%s AND action LIKE 'ticket:%%' "
            "ORDER BY created_at, event_id",
            (claim_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def state_from_events(events: list[dict[str, Any]]) -> str:
    state = "none"
    for event in events:
        action = str(event.get("action") or "")
        if action.startswith("ticket:"):
            name = action.split(":", 1)[1]
            state = TICKET_STATE.get(name, state)
    return state


def legacy_ticket_state(claim_id: str) -> str:
    return state_from_events(legacy_ticket_events(claim_id))


def legacy_positions(claim_id: str) -> list[EvidencePosition]:
    with core_connection() as pg:
        set_search_path(pg, "claims")
        rows = pg.execute(
            "SELECT * FROM claims.claim_card_evidence WHERE claim_id=%s ORDER BY evidence_id",
            (claim_id,),
        ).fetchall()
    positions = []
    for row in rows:
        relation = str(row.get("relation") or "neutral")
        if relation not in {"supports", "opposes", "neutral"}:
            relation = "neutral"
        ref = EvidenceRef.from_claim_row(dict(row))
        digest = hashlib.sha1(f"legacy:{claim_id}:{row.get('evidence_id')}".encode()).hexdigest()[:20]
        positions.append(
            EvidencePosition(
                position_id=f"legacy_pos_{digest}",
                agent_id="legacy_claims",
                agent_version="pre-arbitration",
                stance=relation,
                evidence_refs=(ref,),
                rationale="projected from legacy claim evidence",
            )
        )
    return positions


def dual_read_claim(claim_id: str, store: PostgresArbitrationStore | None = None) -> dict[str, Any]:
    """Return both legacy and new arbitration views without changing the decision path."""
    events = legacy_ticket_events(claim_id)
    legacy_state = state_from_events(events)
    store = store or PostgresArbitrationStore()
    cases = store.list_cases(subject_type="claim", subject_id=claim_id)
    new_state = None
    if cases:
        with core_connection() as pg:
            set_search_path(pg, "arbitration")
            row = pg.execute(
                "SELECT state FROM arbitration.cases WHERE case_id=%s",
                (cases[0].case_id,),
            ).fetchone()
        new_state = str(row["state"]) if row else None
    source = "both" if cases and events else ("arbitration" if cases else ("legacy" if events else "none"))
    return {
        "claim_id": claim_id,
        "source": source,
        "state": new_state or legacy_state,
        "legacy": {"state": legacy_state, "events": events},
        "arbitration": {
            "cases": [
                {
                    "case_id": case.case_id,
                    "subject_type": case.subject.subject_type,
                    "subject_id": case.subject.subject_id,
                    "opened_at": case.opened_at,
                    "positions": len(case.positions),
                }
                for case in cases
            ],
        },
    }
