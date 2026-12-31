"""Canonical watch profile config bounds and read-side normalization.

Write validation lives in ``pg_store.validate_profile_config``.  This module
keeps the shared bounds/defaults and the safe read-side normalization used
when legacy PostgreSQL rows still contain invalid values (NS-07).
"""

from __future__ import annotations

import math
from typing import Any, Dict

INTERVAL_DAYS_MIN = 1
INTERVAL_DAYS_MAX = 365
INTERVAL_DAYS_DEFAULT = 3
PROFILE_INT_BOUNDS = {
    "window_days": (1, 365),
    "top_journal_count": (1, 200),
    "max_items": (1, 5),
    "same_journal_limit": (1, 5),
}
PROFILE_INT_DEFAULTS = {
    "window_days": 7,
    "top_journal_count": 30,
    "max_items": 3,
    "same_journal_limit": 2,
}
PROFILE_CHOICES = {
    "language": {"zh", "en"},
    "delivery": {"dsh"},
    "metric_type": {"openalex", "sjr"},
}
PROFILE_CHOICE_DEFAULTS = {
    "language": "zh",
    "delivery": "dsh",
    "metric_type": "openalex",
}
METRIC_MIN = 0.0
METRIC_MAX = 1000.0


def normalize_profile_int(
    value: Any,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    """Return an in-range integer, or ``default`` for legacy/bad values."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value if minimum <= value <= maximum else default


def normalize_profile_choice(value: Any, allowed: set[str], default: str) -> str:
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in allowed:
            return normalized
    return default


def normalize_profile_row(row: Dict[str, Any] | None) -> Dict[str, Any] | None:
    """Return a copy with invalid legacy values replaced by safe defaults.

    Only keys present in the row are normalized; the function never adds
    unrelated columns to a partial row (e.g. a test double).
    """
    if row is None:
        return None
    out = dict(row)
    if "interval_days" in out:
        out["interval_days"] = normalize_profile_int(
            out["interval_days"],
            INTERVAL_DAYS_DEFAULT,
            INTERVAL_DAYS_MIN,
            INTERVAL_DAYS_MAX,
        )
    for field, (minimum, maximum) in PROFILE_INT_BOUNDS.items():
        if field in out:
            out[field] = normalize_profile_int(
                out[field], PROFILE_INT_DEFAULTS[field], minimum, maximum
            )
    for field, allowed in PROFILE_CHOICES.items():
        if field in out:
            out[field] = normalize_profile_choice(
                out[field], allowed, PROFILE_CHOICE_DEFAULTS[field]
            )
    if "enabled" in out:
        value = out["enabled"]
        if isinstance(value, bool):
            out["enabled"] = int(value)
        elif isinstance(value, int) and value in (0, 1):
            out["enabled"] = value
        else:
            out["enabled"] = 1
    if "metric_min" in out:
        value = out["metric_min"]
        if value is None:
            pass
        elif isinstance(value, bool) or not isinstance(value, (int, float)):
            out["metric_min"] = None
        else:
            number = float(value)
            out["metric_min"] = (
                number
                if math.isfinite(number) and METRIC_MIN <= number <= METRIC_MAX
                else None
            )
    return out
