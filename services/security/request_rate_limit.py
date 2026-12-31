"""Process-local frequency limiter for expensive QA/review endpoints."""

from __future__ import annotations

import os
import threading
import time

from flask import has_request_context, request

from services.db.login_rate_limit_store import PgLoginLimiter
from services.security import login_limiter
from services.security.principal import current

DEFAULT_LIMIT = 20
DEFAULT_WINDOW_SECONDS = 60.0
MAX_ENTRIES = 4096


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        return default


def _env_float(name: str, default: float, minimum: float = 1.0) -> float:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(minimum, float(raw))
    except ValueError:
        return default


def limits() -> tuple[int, float]:
    return (
        _env_int("SCIPAL_LLM_RATE_LIMIT", DEFAULT_LIMIT),
        _env_float("SCIPAL_LLM_RATE_WINDOW_SECONDS", DEFAULT_WINDOW_SECONDS),
    )


class WindowRateLimiter:
    """Fixed-window counters scoped by caller-provided key."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[float, int]] = {}

    def allow(self, key: str, limit: int, window: float) -> bool:
        now = time.monotonic()
        with self._lock:
            started, count = self._entries.get(key, (now, 0))
            if now - started >= window:
                started, count = now, 0
            if count >= limit:
                self._entries[key] = (started, count)
                return False
            self._entries[key] = (started, count + 1)
            if len(self._entries) > MAX_ENTRIES:
                cutoff = now - window
                self._entries = {
                    item_key: value
                    for item_key, value in self._entries.items()
                    if value[0] >= cutoff
                }
            return True


def _shared_store():
    store = login_limiter.store()
    return store if isinstance(store, PgLoginLimiter) else None


class SharedWindowRateLimiter:
    """Use PostgreSQL when configured, otherwise keep a local window limiter."""

    def __init__(self, shared_store=None) -> None:
        self._local = WindowRateLimiter()
        self._shared_store = shared_store

    def allow(self, key: str, limit: int, window: float) -> bool:
        store = (
            self._shared_store
            if self._shared_store is not None
            else _shared_store()
        )
        if store is None:
            return self._local.allow(key, limit, window)
        return store.reserve(
            "llm_rate", key, limit=limit, window=window
        ).allowed


def request_actor() -> str:
    if not has_request_context():
        return "unknown"
    principal = current()
    if principal is not None and principal.user_id:
        return f"{principal.kind}:{principal.user_id}@{principal.workspace_id}"
    return f"ip:{request.remote_addr or 'unknown'}"
