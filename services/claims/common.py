"""Shared claim constants and event helpers without service imports."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone

RELATIONS = {"supports", "refutes", "mentions", "underdetermines"}
DECISIONS = {"accept", "revise", "reject", "contest"}
SCOPES = {"working", "formal"}
_PMC_VERSION_RE = re.compile(r"^(paper_PMC\d+)(?:_[0-9a-f]{8}(?:_xml)?)?$")


def canonical_paper_id(value: str) -> str:
    """Collapse versioned PMC aliases to one paper identity for independence checks."""
    value = str(value or "").strip()
    match = _PMC_VERSION_RE.match(value)
    return match.group(1) if match else value


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _event_row(claim_id: str, action: str, actor: str, note: str, now: str) -> dict:
    return {
        "event_id": f"evt_{hashlib.sha1((claim_id + action + now).encode()).hexdigest()[:12]}",
        "claim_id": claim_id,
        "action": action,
        "actor": actor,
        "note": note,
        "created_at": now,
    }
