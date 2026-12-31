"""Rate-limit stores for failed login attempts.

The PostgreSQL store records one attempt with a single ``INSERT ... ON
CONFLICT ... RETURNING`` statement, so the increment and the threshold
decision always observe the same row version across workers.  The in-memory
store is only for single-process development and tests.
"""

from __future__ import annotations

import hashlib
import logging
import random
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable


logger = logging.getLogger(__name__)

PRUNE_AFTER_SECONDS = 86400.0


@dataclass(frozen=True)
class LoginDecision:
    """Result of reserving one login attempt against a rate-limit window."""

    allowed: bool
    count: int
    retry_after: float


class LoginLimiterUnavailable(RuntimeError):
    """Raised when the shared limiter store cannot answer safely."""


def _key_digest(scope: str, key: str) -> str:
    return hashlib.sha256(f"{scope}\x00{key}".encode("utf-8")).hexdigest()


class InMemoryLoginLimiter:
    """Thread-safe in-process limiter (not shared between workers)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str], tuple[int, float]] = {}

    @property
    def buckets(self) -> dict[tuple[str, str], tuple[int, float]]:
        return self._buckets

    def reserve(
        self,
        scope: str,
        key: str,
        *,
        limit: int,
        window: float,
        now: float | None = None,
    ) -> LoginDecision:
        current = time.time() if now is None else float(now)
        window = max(1.0, float(window))
        digest = _key_digest(scope, key)
        with self._lock:
            count, reset = self._buckets.get((scope, digest), (0, 0.0))
            if current >= reset:
                count, reset = 0, current + window
            count += 1
            self._buckets[(scope, digest)] = (count, reset)
            return LoginDecision(
                allowed=count <= limit,
                count=count,
                retry_after=max(0.0, reset - current),
            )

    def clear(self, scope: str, key: str) -> None:
        with self._lock:
            self._buckets.pop((scope, _key_digest(scope, key)), None)

    def release(self, scope: str, key: str, *, window: float) -> None:
        """Undo a success reservation without erasing earlier failures."""
        current = time.time()
        digest = _key_digest(scope, key)
        with self._lock:
            count, reset = self._buckets.get((scope, digest), (0, 0.0))
            if not reset or current >= reset:
                self._buckets.pop((scope, digest), None)
                return
            if count <= 1:
                self._buckets.pop((scope, digest), None)
            else:
                self._buckets[(scope, digest)] = (count - 1, reset)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def prune(self, *, now: float | None = None) -> None:
        current = time.time() if now is None else float(now)
        with self._lock:
            stale = [key for key, (_, reset) in self._buckets.items() if current >= reset]
            for key in stale:
                self._buckets.pop(key, None)


class PgLoginLimiter:
    """PostgreSQL-backed limiter shared by every API worker."""

    _RESERVE_SQL = """
        INSERT INTO public.login_rate_limits (scope, key_hash, window_started, failures)
        VALUES (%s, %s, now(), 1)
        ON CONFLICT (scope, key_hash) DO UPDATE SET
            failures = CASE
                WHEN public.login_rate_limits.window_started
                     <= now() - make_interval(secs => %s)
                THEN 1
                ELSE public.login_rate_limits.failures + 1
            END,
            window_started = CASE
                WHEN public.login_rate_limits.window_started
                     <= now() - make_interval(secs => %s)
                THEN now()
                ELSE public.login_rate_limits.window_started
            END
        RETURNING failures,
            GREATEST(
                0,
                EXTRACT(
                    EPOCH FROM (
                        window_started + make_interval(secs => %s) - now()
                    )
                )
            ) AS retry_after
    """
    _CLEAR_SQL = (
        "DELETE FROM public.login_rate_limits "
        "WHERE scope = %s AND key_hash = %s"
    )
    _RELEASE_SQL = """
        UPDATE public.login_rate_limits
        SET failures = failures - 1
        WHERE scope = %s
          AND key_hash = %s
          AND failures > 0
          AND window_started > now() - make_interval(secs => %s)
    """
    _RESET_SQL = "DELETE FROM public.login_rate_limits"
    _PRUNE_SQL = (
        "DELETE FROM public.login_rate_limits "
        "WHERE window_started < now() - make_interval(secs => %s)"
    )

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        prune_probability: float = 0.01,
        rand: Callable[[], float] = random.random,
    ) -> None:
        self._connection_factory = connection_factory
        self._prune_probability = prune_probability
        self._rand = rand

    def _connection(self):
        if self._connection_factory is not None:
            return self._connection_factory()
        from services.db.pg_pool import auth_connection

        return auth_connection()

    def _execute(self, sql: str, params: tuple[Any, ...]) -> Any:
        try:
            with self._connection() as conn:
                return conn.execute(sql, params)
        except Exception as exc:  # noqa: BLE001 - fail closed on any store error
            raise LoginLimiterUnavailable(
                "login rate-limit store unavailable"
            ) from exc

    def reserve(
        self,
        scope: str,
        key: str,
        *,
        limit: int,
        window: float,
        now: float | None = None,
    ) -> LoginDecision:
        digest = _key_digest(scope, key)
        window = max(1.0, float(window))
        try:
            with self._connection() as conn:
                row = conn.execute(
                    self._RESERVE_SQL,
                    (scope, digest, window, window, window),
                ).fetchone()
                if self._prune_probability and self._rand() < self._prune_probability:
                    conn.execute(self._PRUNE_SQL, (PRUNE_AFTER_SECONDS,))
        except Exception as exc:  # noqa: BLE001 - fail closed on any store error
            raise LoginLimiterUnavailable(
                "login rate-limit store unavailable"
            ) from exc
        if row is None:
            raise LoginLimiterUnavailable("login rate-limit store returned no row")
        if isinstance(row, dict):
            failures = int(row["failures"])
            retry_after = float(row["retry_after"])
        else:
            failures, retry_after = int(row[0]), float(row[1])
        return LoginDecision(
            allowed=failures <= limit,
            count=failures,
            retry_after=max(0.0, retry_after),
        )

    def clear(self, scope: str, key: str) -> None:
        self._execute(self._CLEAR_SQL, (scope, _key_digest(scope, key)))

    def release(self, scope: str, key: str, *, window: float) -> None:
        self._execute(
            self._RELEASE_SQL,
            (scope, _key_digest(scope, key), max(1.0, float(window))),
        )

    def reset(self) -> None:
        self._execute(self._RESET_SQL, ())

    def prune(self, *, now: float | None = None) -> None:
        self._execute(self._PRUNE_SQL, (PRUNE_AFTER_SECONDS,))
