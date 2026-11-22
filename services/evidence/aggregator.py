"""S4 read-only evidence aggregation. No truth score."""
from __future__ import annotations

from collections import Counter
from typing import Any

from services.db.pg_pool import core_connection

SUPPORT = {"supports", "support", "supported"}
OPPOSE = {"opposes", "oppose", "refutes", "refuted", "contradicts"}
NEUTRAL = {"neutral", "mixed", "unclear"}


def relation_bucket(value: str) -> str:
    text = (value or "").strip().lower()
    if text in SUPPORT:
        return "support"
    if text in OPPOSE:
        return "oppose"
    if text in NEUTRAL:
        return "neutral"
    return "unknown"


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    claims: dict[str, dict[str, Any]] = {}
    for row in rows:
        claim_id = str(row.get("claim_id") or "")
        if not claim_id:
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
                "evidence_level": "not_available",
            }
        )
    return {"claims": sorted(result, key=lambda x: x["claim_id"]), "count": len(result)}


def summarize_claims() -> dict[str, Any]:
    with core_connection() as pg:
        rows = [
            dict(row)
            for row in pg.execute(
                "SELECT e.claim_id,e.relation,e.strength,e.paper_id,p.journal "
                "FROM claim_card_evidence e LEFT JOIN papers p ON p.paper_id=e.paper_id "
                "ORDER BY e.claim_id"
            ).fetchall()
        ]
    return aggregate(rows)
