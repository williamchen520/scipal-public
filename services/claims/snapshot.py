"""Read-only claim snapshots for downstream contexts.

Publication must consume this port instead of importing claim tables directly.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ClaimSnapshot:
    claim_id: str
    scope: str
    status: str
    claim_text: str
    content_hash: str
    evidence: tuple[dict[str, Any], ...]
    updated_at: str = ""

    def to_source(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "scope": self.scope,
            "status": self.status,
            "claim_text": self.claim_text,
            "content_hash": self.content_hash,
        }


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def get_claim_snapshot(claim_id: str) -> ClaimSnapshot | None:
    from services.claims import pg_read

    claim = pg_read.get_claim(claim_id)
    if not claim:
        return None
    text = str(claim.get("claim_text") or "")
    return ClaimSnapshot(
        claim_id=str(claim["claim_id"]),
        scope=str(claim.get("scope") or ""),
        status=str(claim.get("status") or ""),
        claim_text=text,
        content_hash=_hash(text),
        evidence=tuple(dict(item) for item in (claim.get("evidence") or [])),
        updated_at=str(claim.get("updated_at") or ""),
    )


def signoff_audit(claim_id: str) -> tuple[bool, dict[str, Any]]:
    """Recompute the evidence checks needed by a claim_signoff artifact."""
    from services.evidence.anchors import attach_anchors

    snapshot = get_claim_snapshot(claim_id)
    if not snapshot:
        return False, {"reason": "claim not found"}
    rows = attach_anchors(list(snapshot.evidence))
    support = [row for row in rows if row.get("relation") == "supports"]
    node_ids = [str(row.get("node_id") or "") for row in rows if row.get("node_id")]
    strengths = []
    for row in rows:
        try:
            strengths.append(float(row.get("strength")))
        except (TypeError, ValueError):
            strengths.append(None)
    anchors = [row.get("anchor") or {} for row in rows]
    checks = {
        "has_evidence": bool(rows),
        "has_support": bool(support),
        "all_anchored": bool(rows) and all(a.get("status") == "complete" for a in anchors),
        "strength_valid": all(s is not None and 0.0 <= s <= 1.0 for s in strengths),
        "no_duplicate_nodes": len(node_ids) == len(set(node_ids)),
    }
    return all(checks.values()), {"claim_id": claim_id, "checks": checks}
