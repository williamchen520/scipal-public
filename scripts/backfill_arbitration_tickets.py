#!/usr/bin/env python3
"""Project legacy claims.claim_card_events ticket:* into arbitration.*.

Idempotent: deterministic case/position/event ids and ON CONFLICT DO NOTHING.
Legacy rows are never deleted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.arbitration.adapters.claims import (  # noqa: E402
    legacy_positions,
    legacy_ticket_events,
    state_from_events,
)
from services.arbitration.contracts import ArbitrationCase, ArbitrationPolicy, ArbitrationSubject  # noqa: E402
from services.arbitration.store import PostgresArbitrationStore  # noqa: E402
from services.db.pg_pool import core_connection  # noqa: E402
from services.db.tenant_pilot import set_search_path  # noqa: E402


def claim_ids() -> list[str]:
    with core_connection() as pg:
        set_search_path(pg, "claims")
        rows = pg.execute(
            "SELECT DISTINCT claim_id FROM claims.claim_card_events "
            "WHERE action LIKE 'ticket:%%' ORDER BY claim_id"
        ).fetchall()
    return [str(row["claim_id"]) for row in rows]


def case_id(claim_id: str) -> str:
    return "case_legacy_" + hashlib.sha1(claim_id.encode()).hexdigest()[:16]


def project(claim_id: str, store: PostgresArbitrationStore, dry_run: bool) -> dict:
    events = legacy_ticket_events(claim_id)
    cid = case_id(claim_id)
    positions = legacy_positions(claim_id)
    state = state_from_events(events)
    result = {"claim_id": claim_id, "case_id": cid, "events": len(events), "positions": len(positions), "state": state}
    if dry_run:
        return result
    store.create_case(
        ArbitrationCase(
            case_id=cid,
            subject=ArbitrationSubject(subject_type="claim", subject_id=claim_id),
            policy=ArbitrationPolicy(),
            positions=tuple(positions),
            opened_by=str(events[0].get("actor") or "legacy") if events else "legacy",
            opened_at=str(events[0].get("created_at") or "") if events else "",
        )
    )
    for position in positions:
        store.add_position(cid, position)
    for event in events:
        action = str(event.get("action") or "")
        if not action.startswith("ticket:"):
            continue
        store.append_event(
            cid,
            action,
            actor=str(event.get("actor") or ""),
            payload={"note": event.get("note") or ""},
            event_id="legacy_" + str(event.get("event_id") or ""),
            legacy_source="claims.claim_card_events",
            created_at=str(event.get("created_at") or ""),
        )
    store.update_state(cid, state)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    store = PostgresArbitrationStore()
    results = [project(claim_id, store, args.dry_run) for claim_id in claim_ids()]
    print(json.dumps({"dry_run": args.dry_run, "cases": len(results), "results": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
