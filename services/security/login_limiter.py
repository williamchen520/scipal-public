"""Login rate-limit policy: username and client-IP dimensions.

Failures are counted per normalized username and per client IP.  Counters are
cleared/refunded on successful authentication.  When PostgreSQL is configured
the shared store is used so every worker observes the same thresholds; local
single-process development without a DSN uses an in-process store.
"""

from __future__ import annotations

import logging
import os
import threading

from services.db.login_rate_limit_store import (
    InMemoryLoginLimiter,
    LoginDecision,
    LoginLimiterUnavailable,
    PgLoginLimiter,
)


logger = logging.getLogger(__name__)

USER_MAX_FAILURES = 5
USER_WINDOW_SECONDS = 300.0
IP_MAX_FAILURES = 30
IP_WINDOW_SECONDS = 900.0

_DEFAULT_MEMORY = InMemoryLoginLimiter()
_STORE = None
_LOCK = threading.Lock()


def configure(store) -> None:
    """Inject a store (tests configure the in-memory limiter)."""
    global _STORE
    with _LOCK:
        _STORE = store


def default_memory_limiter() -> InMemoryLoginLimiter:
    return _DEFAULT_MEMORY


def store():
    """Return the configured rate-limit store (shared PostgreSQL or memory)."""
    return _store()


def _dsn_configured() -> bool:
    return any(
        (os.environ.get(name) or "").strip()
        for name in ("SCIPAL_AUTH_DSN", "SCIPAL_CORE_DSN", "SCIPAL_PG_DSN")
    )


def _store():
    global _STORE
    if _STORE is not None:
        return _STORE
    with _LOCK:
        if _STORE is None:
            _STORE = PgLoginLimiter() if _dsn_configured() else _DEFAULT_MEMORY
    return _STORE


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        logger.warning("Invalid %s value; using default %s", name, default)
        return default


def _env_seconds(name: str, default: float, minimum: float = 1.0) -> float:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(minimum, float(raw))
    except ValueError:
        logger.warning("Invalid %s value; using default %s", name, default)
        return default


def limits() -> dict[str, float]:
    return {
        "user_max": _env_int("SCIPAL_LOGIN_MAX_FAILURES", USER_MAX_FAILURES),
        "user_window": _env_seconds(
            "SCIPAL_LOGIN_WINDOW_SECONDS", USER_WINDOW_SECONDS
        ),
        "ip_max": _env_int("SCIPAL_LOGIN_IP_MAX_FAILURES", IP_MAX_FAILURES),
        "ip_window": _env_seconds(
            "SCIPAL_LOGIN_IP_WINDOW_SECONDS", IP_WINDOW_SECONDS
        ),
    }


def normalize_key(scope: str, key: str) -> str:
    value = (key or "").strip()
    if scope == "user":
        return value.lower()
    if scope == "ip":
        return value or "unknown"
    return value


def reserve_attempt(username: str, client_ip: str) -> tuple[LoginDecision, LoginDecision]:
    """Atomically record one attempt in both dimensions before password check."""
    cfg = limits()
    store = _store()
    user = store.reserve(
        "user",
        normalize_key("user", username),
        limit=int(cfg["user_max"]),
        window=float(cfg["user_window"]),
    )
    ip = store.reserve(
        "ip",
        normalize_key("ip", client_ip),
        limit=int(cfg["ip_max"]),
        window=float(cfg["ip_window"]),
    )
    return user, ip


def record_success(username: str, client_ip: str) -> None:
    """Clear the username counter and refund this IP's success reservation."""
    cfg = limits()
    store = _store()
    store.clear("user", normalize_key("user", username))
    store.release(
        "ip",
        normalize_key("ip", client_ip),
        window=float(cfg["ip_window"]),
    )


def reset() -> None:
    """Reset all counters (tests/administration only)."""
    _store().reset()


__all__ = [
    "InMemoryLoginLimiter",
    "LoginDecision",
    "LoginLimiterUnavailable",
    "PgLoginLimiter",
    "configure",
    "default_memory_limiter",
    "limits",
    "normalize_key",
    "record_success",
    "reserve_attempt",
    "reset",
    "store",
]
