"""Read-only claim detail projection for the claim UI (M6b)."""
from __future__ import annotations

from typing import Any

from services.claims import pg_read


def claim_detail(claim_id: str, *, include_anchors: bool = False) -> dict[str, Any] | None:
    claim = pg_read.get_claim(claim_id)
    if not claim:
        return None
    if include_anchors:
        from services.evidence.anchors import attach_anchors

        claim["evidence"] = attach_anchors(list(claim.get("evidence") or []))
    return claim
