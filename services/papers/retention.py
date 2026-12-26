"""ETH-03: retention window for cached full text."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

DEFAULT_DAYS = 90


def retention_days() -> int:
    try:
        return max(0, int(os.environ.get("SCIPAL_PAPER_RETENTION_DAYS", DEFAULT_DAYS)))
    except ValueError:
        return DEFAULT_DAYS


def cutoff_iso(days: int | None = None) -> str:
    window = retention_days() if days is None else days
    return (datetime.now(timezone.utc) - timedelta(days=window)).isoformat()
