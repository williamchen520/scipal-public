"""Constant-time comparisons that tolerate arbitrary Unicode input."""

from __future__ import annotations

import hmac
from typing import Any


def safe_equals(left: Any, right: Any) -> bool:
    """Compare two non-empty secrets as UTF-8 bytes without raising TypeError."""
    if not isinstance(left, str) or not isinstance(right, str):
        return False
    if not left or not right:
        return False
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))
