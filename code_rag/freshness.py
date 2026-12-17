"""P2.1: explicit code index freshness, independent of created_at."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

FRESH = "fresh"
STALE = "stale"
UNVERIFIED = "unverified"


@dataclass(frozen=True)
class Revalidation:
    snapshot_id: str
    commit_sha: str
    status: str
    verified_at: datetime | str | None = None
    verified_by: str = ""
    reason: str = ""


def _as_datetime(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def evaluate_freshness(
    *,
    snapshot_id: str,
    commit_sha: str,
    latest: Revalidation | dict[str, Any] | None,
    now: datetime | None = None,
    max_age_days: float = 30.0,
) -> str:
    if latest is None:
        return UNVERIFIED
    if isinstance(latest, dict):
        latest = Revalidation(
            snapshot_id=str(latest.get("snapshot_id") or ""),
            commit_sha=str(latest.get("commit_sha") or ""),
            status=str(latest.get("status") or ""),
            verified_at=latest.get("verified_at"),
        )
    if latest.status != FRESH:
        return STALE
    if latest.snapshot_id != snapshot_id or latest.commit_sha != commit_sha:
        return STALE
    verified_at = _as_datetime(latest.verified_at)
    if verified_at is None:
        return UNVERIFIED
    now = now or datetime.now(timezone.utc)
    age_days = (now - verified_at).total_seconds() / 86400
    if age_days > max_age_days:
        return STALE
    return FRESH


def needs_reindex(status: str) -> bool:
    return status in {STALE, UNVERIFIED}
