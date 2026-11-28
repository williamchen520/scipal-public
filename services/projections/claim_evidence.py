"""Claim evidence audit projection (M6d)."""
from __future__ import annotations

from typing import Any


def evidence_audit(claim_id: str, claim: dict[str, Any]) -> dict[str, Any]:
    from services.evidence.anchors import attach_anchors
    from services.evidence.reanchor import find_candidates

    rows = attach_anchors(list(claim.get("evidence") or []))
    for row in rows:
        anchor = row.get("anchor") or {}
        if anchor.get("status") != "complete":
            row["reanchor_candidates"] = find_candidates(
                str(row.get("paper_id") or ""), str(row.get("quote") or "")
            )
    support = [row for row in rows if row.get("relation") == "supports"]
    oppose = [row for row in rows if row.get("relation") != "supports"]
    anchors = [row.get("anchor") or {} for row in rows]
    node_ids = [str(row.get("node_id") or "") for row in rows if row.get("node_id")]

    def _strength(value: Any) -> float | None:
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    strengths = [_strength(row.get("strength")) for row in rows]
    checks = {
        "has_evidence": bool(rows),
        "has_support": bool(support),
        "has_opposition": bool(oppose),
        "all_anchored": bool(rows) and all(a.get("status") == "complete" for a in anchors),
        "strength_valid": all(s is not None and 0.0 <= s <= 1.0 for s in strengths),
        "no_duplicate_nodes": len(node_ids) == len(set(node_ids)),
    }
    required = ("has_evidence", "has_support", "all_anchored", "strength_valid", "no_duplicate_nodes")
    return {
        "ok": all(checks[key] for key in required),
        "claim_id": claim_id,
        "counts": {
            "total": len(rows),
            "supports": len(support),
            "opposes": len(oppose),
            "anchored": sum(1 for a in anchors if a.get("status") == "complete"),
            "missing_anchor": sum(1 for a in anchors if a.get("status") != "complete"),
        },
        "checks": checks,
        "rows": [
            {
                "evidence_id": row.get("evidence_id"),
                "sentence_id": row.get("node_id"),
                "paper_id": row.get("paper_id"),
                "relation": row.get("relation"),
                "strength": row.get("strength"),
                "source_type": row.get("source_type"),
                "corpus_snapshot_id": row.get("corpus_snapshot_id"),
                "quote": row.get("quote"),
                "anchor": row.get("anchor"),
                "reanchor_candidates": row.get("reanchor_candidates") or [],
            }
            for row in rows
        ],
    }
