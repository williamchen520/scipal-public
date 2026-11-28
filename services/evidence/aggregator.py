"""S4 read-only evidence aggregation. No truth score."""
from __future__ import annotations

from collections import Counter
from typing import Any

from services.db.pg_pool import core_connection

SUPPORT = {"supports", "support", "supported"}
OPPOSE = {"opposes", "oppose", "refutes", "refuted", "contradicts"}
NEUTRAL = {"neutral", "mixed", "unclear"}
TICKET_STATES = {
    "open": "pending",
    "reviewing": "reviewing",
    "accept_main": "accepted_main",
    "accept_side": "accepted_side",
    "reject_rerun": "rejected_rerun",
    "disputed": "disputed",
}
TICKET_EXCLUDED = {"rejected_rerun", "disputed"}


def relation_bucket(value: str) -> str:
    text = (value or "").strip().lower()
    if text in SUPPORT:
        return "support"
    if text in OPPOSE:
        return "oppose"
    if text in NEUTRAL:
        return "neutral"
    return "unknown"


def aggregate(
    rows: list[dict[str, Any]],
    excluded_claims: set[str] | None = None,
    ticket_states: dict[str, str] | None = None,
) -> dict[str, Any]:
    excluded_claims = excluded_claims or set()
    ticket_states = ticket_states or {}
    ticket_excluded = {
        claim_id for claim_id, state in ticket_states.items() if state in TICKET_EXCLUDED
    }
    effective_excluded = excluded_claims | ticket_excluded
    claims: dict[str, dict[str, Any]] = {}
    for row in rows:
        claim_id = str(row.get("claim_id") or "")
        if not claim_id or claim_id in effective_excluded:
            continue
        item = claims.setdefault(
            claim_id,
            {
                "claim_id": claim_id,
                "support": 0,
                "oppose": 0,
                "neutral": 0,
                "unknown": 0,
                "strength_sum": 0.0,
                "strength_n": 0,
                "journals": Counter(),
                "papers": set(),
                "snapshots": set(),
            },
        )
        item[relation_bucket(str(row.get("relation") or ""))] += 1
        strength = row.get("strength")
        if strength is not None:
            item["strength_sum"] += float(strength)
            item["strength_n"] += 1
        journal = str(row.get("journal") or "").strip()
        if journal:
            item["journals"][journal] += 1
        paper = str(row.get("paper_id") or "").strip()
        if paper:
            item["papers"].add(paper)
        snapshot = str(row.get("corpus_snapshot_id") or "").strip()
        if snapshot:
            item["snapshots"].add(snapshot)
    result = []
    for item in claims.values():
        result.append(
            {
                "claim_id": item["claim_id"],
                "support": item["support"],
                "oppose": item["oppose"],
                "neutral": item["neutral"],
                "unknown": item["unknown"],
                "total": item["support"] + item["oppose"] + item["neutral"] + item["unknown"],
                "papers": len(item["papers"]),
                "mean_strength": round(item["strength_sum"] / item["strength_n"], 3) if item["strength_n"] else None,
                "journals": dict(item["journals"].most_common(10)),
                "snapshots": sorted(item["snapshots"]),
                "snapshot_known": bool(item["snapshots"]),
                "ticket_state": ticket_states.get(item["claim_id"], "none"),
                "evidence_level": "not_available",
            }
        )
    return {
        "claims": sorted(result, key=lambda x: x["claim_id"]),
        "count": len(result),
        "excluded_claims": sorted(excluded_claims),
        "excluded_count": len(excluded_claims),
        "ticket_excluded_claims": sorted(ticket_excluded),
        "ticket_excluded_count": len(ticket_excluded),
    }


def summarize_claims(claim_ids: set[str] | None = None) -> dict[str, Any]:
    with core_connection() as pg:
        excluded_rows = pg.execute(
            """
            SELECT claim_id FROM (
              SELECT claim_id, action,
                     row_number() OVER (PARTITION BY claim_id ORDER BY created_at DESC, event_id DESC) AS rn
              FROM claims.claim_card_events
              WHERE action IN ('anchor_stale','anchor_repaired')
            ) latest WHERE rn=1 AND action='anchor_stale'
            """
        ).fetchall()
        excluded = {str(row["claim_id"]) for row in excluded_rows}
        ticket_rows = pg.execute(
            """
            SELECT claim_id, action FROM (
              SELECT claim_id, action,
                     row_number() OVER (PARTITION BY claim_id ORDER BY created_at DESC, event_id DESC) AS rn
              FROM claims.claim_card_events
              WHERE action LIKE 'ticket:%'
            ) latest WHERE rn=1
            """
        ).fetchall()
        ticket_states = {
            str(row["claim_id"]): TICKET_STATES.get(str(row["action"]).split(":", 1)[1], "none")
            for row in ticket_rows
        }
        if claim_ids is None:
            rows = [
                dict(row)
                for row in pg.execute(
                    "SELECT e.claim_id,e.relation,e.strength,e.paper_id,e.corpus_snapshot_id,p.journal "
                    "FROM claims.claim_card_evidence e LEFT JOIN papers p ON p.paper_id=e.paper_id "
                    "ORDER BY e.claim_id"
                ).fetchall()
            ]
        elif not claim_ids:
            rows = []
        else:
            rows = [
                dict(row)
                for row in pg.execute(
                    "SELECT e.claim_id,e.relation,e.strength,e.paper_id,e.corpus_snapshot_id,p.journal "
                    "FROM claims.claim_card_evidence e LEFT JOIN papers p ON p.paper_id=e.paper_id "
                    "WHERE e.claim_id = ANY(%s) ORDER BY e.claim_id",
                    (sorted(claim_ids),),
                ).fetchall()
            ]
    return aggregate(rows, excluded, ticket_states)
