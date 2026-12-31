"""Signature and replay checks for the H5 digest webhook."""
from __future__ import annotations

import hashlib
import hmac
import time

from services.security.compare import safe_equals

WINDOW_SECONDS = 300


def verify(
    raw: bytes,
    timestamp: str,
    signature: str,
    secret: str,
    *,
    now: float | None = None,
    window: int = WINDOW_SECONDS,
) -> tuple[bool, str]:
    if not secret:
        return False, "webhook secret is not configured"
    if not timestamp or not signature:
        return False, "timestamp and signature are required"
    try:
        sent_at = int(timestamp)
    except ValueError:
        return False, "invalid timestamp"
    current = time.time() if now is None else now
    if abs(current - sent_at) > window:
        return False, "timestamp outside window"
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), timestamp.encode("ascii") + b"." + raw, hashlib.sha256
    ).hexdigest()
    if not safe_equals(signature, expected):
        return False, "signature mismatch"
    return True, "ok"
