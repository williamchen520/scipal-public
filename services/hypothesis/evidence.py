"""S4 read-only evidence view for one hypothesis.

Only claims already linked by a human (`hypothesis_claims`) are considered.
No automatic truth score and no hypothesis status change.
"""
from __future__ import annotations

from typing import Any

from services.db.pg_pool import core_connection
from services.evidence.aggregator import summarize_claims


def hypothesis_evidence(hypothesis_id: str) -> dict[str, Any]:
    with core_connection() as pg:
        hypothesis = pg.execute(
            "SELECT hypothesis_id,title,current_version FROM hypotheses WHERE hypothesis_id=%s",
            (hypothesis_id,),
        ).fetchone()
        if not hypothesis:
            raise ValueError("hypothesis not found")
        links = [dict(row) for row in pg.execute(
            "SELECT claim_id,relation,added_by,added_at,note,based_on_version FROM hypothesis_claims "
            "WHERE hypothesis_id=%s ORDER BY added_at",
            (hypothesis_id,),
        ).fetchall()]
        claim_ids = [str(row["claim_id"]) for row in links]
        claims_meta = {}
        if claim_ids:
            claims_meta = {
                str(row["claim_id"]): dict(row)
                for row in pg.execute(
                    "SELECT claim_id,title,claim_text,status,decision,confidence "
                    "FROM claims.claim_cards WHERE claim_id = ANY(%s)",
                    (claim_ids,),
                ).fetchall()
            }
    result = summarize_claims(set(claim_ids))
    by_id = {str(row["claim_id"]): row for row in result["claims"]}
    current_version = int(hypothesis["current_version"])
    linked = []
    for link in links:
        claim_id = str(link["claim_id"])
        aggregate = by_id.get(claim_id)
        meta = claims_meta.get(claim_id) or {}
        linked.append({
            "claim_id": claim_id,
            "hypothesis_relation": str(link.get("relation") or "neutral"),
            "claim_title": meta.get("title"),
            "claim_status": meta.get("status"),
            "claim_decision": meta.get("decision"),
            "evidence": aggregate,
            "usable": aggregate is not None,
            "based_on_version": link.get("based_on_version"),
            "stale": link.get("based_on_version") is not None
            and int(link["based_on_version"]) < current_version,
        })
    usable = [item["evidence"] for item in linked if item["usable"]]
    summary = {
        "claim_count": len(linked),
        "usable_claim_count": len(usable),
        "not_usable_claim_count": len(linked) - len(usable),
        "support": sum(int(item["support"]) for item in usable),
        "oppose": sum(int(item["oppose"]) for item in usable),
        "neutral": sum(int(item["neutral"]) for item in usable),
        "unknown": sum(int(item["unknown"]) for item in usable),
        "evidence_count": sum(int(item["total"]) for item in usable),
        "mean_strength": (
            round(sum(float(item["mean_strength"] or 0) for item in usable) / len(usable), 3)
            if usable else None
        ),
        "evidence_level": "not_available",
        "snapshot_known": all(bool(item["snapshot_known"]) for item in usable) if usable else False,
        "excluded": {
            "claim_count": int(result["excluded_count"]),
            "ticket_count": int(result["ticket_excluded_count"]),
            "claim_ids": list(result["excluded_claims"]),
            "ticket_claim_ids": list(result["ticket_excluded_claims"]),
        },
        "excluded_claim_ids": list(result["excluded_claims"]),
        "ticket_excluded_claim_ids": list(result["ticket_excluded_claims"]),
        "stale_claim_count": sum(1 for item in linked if item["stale"]),
    }
    return {
        "hypothesis_id": hypothesis_id,
        "title": hypothesis["title"],
        "current_version": int(hypothesis["current_version"]),
        "claims": linked,
        "summary": summary,
        "excluded_claim_count": int(result["excluded_count"]),
        "ticket_excluded_count": int(result["ticket_excluded_count"]),
        "truth_score": "not_available",
    }
