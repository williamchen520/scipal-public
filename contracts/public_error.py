"""Public error payload rules for legacy JSON routes.

Legacy routes return ``{"error": "..."}`` (often with ``"ok": False``) and
sometimes use a computed HTTP status.  Two rules keep the public text safe
without flattening useful 4xx hints:

1. 4xx: business validation text is allowed.  The caller passes the domain
   error message explicitly; unexpected exceptions must use a fixed message.
2. 5xx (and malformed/unknown status): the public text is always fixed.  Any
   nested field named ``error`` / ``errors`` / ``detail`` / ``details`` /
   ``message`` / ``traceback`` / ``exception`` is replaced recursively.

``public_error`` returns ``(payload, status)``; routes serialize ``payload``
with ``jsonify`` themselves so this module stays framework-free.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

DEFAULT_PUBLIC_5XX_ERROR = "Internal server error"
REDACTED_KEYS = frozenset(
    {
        "error",
        "errors",
        "detail",
        "details",
        "message",
        "traceback",
        "exception",
    }
)


def normalize_status(status: Any) -> int:
    """Return a valid HTTP error status; unknown values become 500."""
    try:
        code = int(status)
    except (TypeError, ValueError):
        return 500
    return code if 400 <= code <= 599 else 500


def _redact(value: Any, fallback: str) -> Any:
    if isinstance(value, Mapping):
        return {
            key: (fallback if key in REDACTED_KEYS else _redact(item, fallback))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item, fallback) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact(item, fallback) for item in value)
    return value


def public_error(
    payload: Any,
    status: Any,
    *,
    fallback: str = DEFAULT_PUBLIC_5XX_ERROR,
) -> tuple[Any, int]:
    """Return ``(payload, status)`` with 5xx error text, including nested
    fields, replaced by ``fallback``.  4xx payloads (business text) pass
    through unchanged.
    """
    code = normalize_status(status)
    if code < 500:
        return payload, code
    safe = fallback or DEFAULT_PUBLIC_5XX_ERROR
    if not isinstance(payload, Mapping):
        return {"error": safe}, code
    redacted = _redact(dict(payload), safe)
    redacted.setdefault("error", safe)
    return redacted, code
