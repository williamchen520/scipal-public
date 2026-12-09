"""Request parameter clamping (DOS-09)."""

from __future__ import annotations


def clamp_int(name: str, default: int, lo: int, hi: int, value=None) -> int:
    """Parse and clamp an integer query parameter; invalid input uses default."""
    if value is None or value == "":
        return max(lo, min(hi, int(default)))
    try:
        number = int(value)
    except (TypeError, ValueError):
        return max(lo, min(hi, int(default)))
    return max(lo, min(hi, number))
