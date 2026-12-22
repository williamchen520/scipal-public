"""Explicit re-handoff flow after TS Agent context/compaction failure."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from services.agents.bio_context_handoff import provider_handoff
from services.runtime.bio_context import validate_context_pack
from services.runtime.ts_agent_context import validate_context_anchor
from services.runtime.ts_agent_snapshot import get_snapshot


class RehandoffError(ValueError):
    def __init__(self, message: str, code: str = "rehandoff_error") -> None:
        super().__init__(message)
        self.code = code


def rehandoff_from_snapshot(
    snapshot_id: str,
    *,
    provider: str,
    allowed_tools: list[str] | tuple[str, ...] = (),
    now: datetime | None = None,
) -> dict[str, Any]:
    snapshot = get_snapshot(snapshot_id, now=now)
    if snapshot is None:
        raise RehandoffError(
            "context snapshot is unavailable or expired", "snapshot_unavailable",
        )
    pack = snapshot.get("snapshot_json")
    anchor = snapshot.get("anchor_json")
    errors = validate_context_pack(pack)
    if errors:
        raise RehandoffError("; ".join(errors), "invalid_snapshot")
    errors = validate_context_anchor(anchor)
    if errors:
        raise RehandoffError("; ".join(errors), "invalid_snapshot")
    if str(anchor.get("context_digest") or "") != str(pack.get("context_digest") or ""):
        raise RehandoffError("snapshot anchor digest mismatch", "digest_mismatch")
    handoff = provider_handoff(pack, provider=provider, allowed_tools=allowed_tools)
    return {
        "snapshot_id": str(snapshot.get("snapshot_id") or snapshot_id),
        "reason": "rehandoff_after_compaction_failure",
        "anchor": anchor,
        "handoff": handoff,
    }
