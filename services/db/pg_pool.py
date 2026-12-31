"""Shared PostgreSQL connection pool.

One pool per DSN, sized by environment variables:
  SCIPAL_PG_POOL_MIN      default 1
  SCIPAL_PG_POOL_MAX      default 10
  SCIPAL_PG_POOL_TIMEOUT  default 5 seconds
"""

from __future__ import annotations

import logging
import os
import threading
from contextlib import nullcontext
from typing import Any, Dict, Optional

_POOLS: Dict[str, Any] = {}
_LOCK = threading.Lock()
_SPAN_FACTORY = None


def set_span_factory(factory) -> None:
    """Allow the observability layer to attach DB spans without an import cycle."""
    global _SPAN_FACTORY
    _SPAN_FACTORY = factory


def _trace_span(name: str, kind: str, attributes: dict):
    if _SPAN_FACTORY is None:
        return nullcontext()
    return _SPAN_FACTORY(name, kind, attributes)


def pool_settings() -> dict:
    return {
        "min_size": max(0, int(os.environ.get("SCIPAL_PG_POOL_MIN", "1"))),
        "max_size": max(1, int(os.environ.get("SCIPAL_PG_POOL_MAX", "10"))),
        "timeout": max(0.1, float(os.environ.get("SCIPAL_PG_POOL_TIMEOUT", "5"))),
    }


def _dsn(dsn: Optional[str] = None) -> str:
    value = (dsn or os.environ.get("SCIPAL_PG_DSN", "")).strip()
    if not value:
        raise RuntimeError("SCIPAL_PG_DSN or SCIPAL_CORE_DSN is not configured")
    return value


def _configure(conn) -> None:
    """Bound every pooled session so a slow query cannot pin the pool."""
    statement_ms = max(1000, int(os.environ.get("SCIPAL_PG_STATEMENT_TIMEOUT_MS", "30000")))
    idle_ms = max(1000, int(os.environ.get("SCIPAL_PG_IDLE_TX_TIMEOUT_MS", "60000")))
    with conn.cursor() as cur:
        cur.execute(f"SET statement_timeout = {statement_ms}")
        cur.execute(f"SET idle_in_transaction_session_timeout = {idle_ms}")
    conn.commit()


def _reset(conn) -> None:
    """Reset pooled session state before returning it to the pool."""
    try:
        conn.rollback()
    except Exception:  # noqa: BLE001
        pass
    with conn.cursor() as cur:
        cur.execute("SET search_path TO public")
    conn.commit()


def _get_pool(dsn: str):
    """Lazy-import psycopg_pool so non-PG installs still import this module."""
    with _LOCK:
        if dsn in _POOLS:
            return _POOLS[dsn]
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        cfg = pool_settings()
        pool = ConnectionPool(
            conninfo=dsn,
            min_size=cfg["min_size"],
            max_size=cfg["max_size"],
            timeout=cfg["timeout"],
            kwargs={"row_factory": dict_row},
            configure=_configure,
            reset=_reset,
            name="scipal-pg",
            open=True,
        )
        _POOLS[dsn] = pool
        return pool


class PooledConnection:
    """Connection lease that returns to the pool on close/context exit."""

    def __init__(self, pool, conn):
        self._pool = pool
        self._conn = conn
        self._closed = False

    def __getattr__(self, name: str):
        return getattr(self._conn, name)

    def execute(self, query, params=None, **kwargs):
        with _trace_span("db.sql", "db", _sql_attributes(query)):
            if params is None:
                return self._conn.execute(query, **kwargs)
            return self._conn.execute(query, params, **kwargs)

    def executemany(self, query, params_seq, **kwargs):
        with _trace_span("db.sql", "db", _sql_attributes(query)):
            return self._conn.executemany(query, params_seq, **kwargs)

    def cursor(self, *args, **kwargs):
        return PooledCursor(self._conn.cursor(*args, **kwargs))

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self._finish(commit=exc_type is None)
        return False

    def _finish(self, *, commit: bool) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if commit:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._pool.putconn(self._conn)

    def close(self) -> None:
        """Return the lease; never commit uncommitted work."""
        self._finish(commit=False)


def _sql_attributes(query) -> dict[str, Any]:
    text = str(query or "").strip()
    operation = text.split(None, 1)[0].upper() if text else ""
    return {"operation": operation, "statement": text[:300]}


class PooledCursor:
    """Cursor wrapper that traces each SQL statement."""

    def __init__(self, cursor):
        self._cursor = cursor

    def __getattr__(self, name: str):
        return getattr(self._cursor, name)

    def __enter__(self):
        self._cursor.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        return self._cursor.__exit__(exc_type, exc, tb)

    def __iter__(self):
        return iter(self._cursor)

    def execute(self, query, params=None, **kwargs):
        with _trace_span("db.sql", "db", _sql_attributes(query)):
            if params is None:
                return self._cursor.execute(query, **kwargs)
            return self._cursor.execute(query, params, **kwargs)

    def executemany(self, query, params_seq, **kwargs):
        with _trace_span("db.sql", "db", _sql_attributes(query)):
            return self._cursor.executemany(query, params_seq, **kwargs)


def pg_connection(dsn: Optional[str] = None):
    """Return a pooled connection lease.

    Falls back to a direct psycopg connection when psycopg_pool is unavailable
    or the pool cannot be created, so existing deployments keep working.
    """
    dsn = _dsn(dsn)
    try:
        pool = _get_pool(dsn)
        return PooledConnection(pool, pool.getconn())
    except ImportError:
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(dsn, row_factory=dict_row)


def auth_connection():
    """Authentication/identity connection.

    Defaults to SCIPAL_AUTH_DSN; otherwise the auth schema lives in
    scipal_core. Set the DSN option search_path=auth,public when auth is a
    schema in the core DB.
    """
    dsn = (
        os.environ.get("SCIPAL_AUTH_DSN", "").strip()
        or os.environ.get("SCIPAL_CORE_DSN", "").strip()
        or os.environ.get("SCIPAL_PG_DSN", "").strip()
    )
    if not dsn:
        raise RuntimeError("SCIPAL_AUTH_DSN/SCIPAL_CORE_DSN is not configured")
    conn = pg_connection(dsn)
    conn.execute("SET search_path TO auth, public")
    return conn


def core_connection():
    """Business-core connection: users, projects, experiments, notes, tasks."""
    dsn = os.environ.get("SCIPAL_CORE_DSN", "").strip()
    if not dsn:
        dsn = os.environ.get("SCIPAL_PG_DSN", "").strip()
    if not dsn:
        raise RuntimeError("SCIPAL_CORE_DSN is not configured")
    return pg_connection(dsn)


def harness_connection():
    """Harness control-plane connection.

    Uses a dedicated harness DSN when configured so DSH-facing Harness MCP
    processes do not need the full core DSN. Falls back to the core DSN for
    local development and existing deployments.
    """
    dsn = (
        os.environ.get("SCIPAL_HARNESS_DSN", "").strip()
        or os.environ.get("SCIPAL_CORE_DSN", "").strip()
        or os.environ.get("SCIPAL_PG_DSN", "").strip()
    )
    if not dsn:
        raise RuntimeError("SCIPAL_HARNESS_DSN/SCIPAL_CORE_DSN is not configured")
    return pg_connection(dsn)


def main_read_connection():
    """Read-only corpus connection for bibliographic reads."""
    dsn = (
        os.environ.get("SCIPAL_PG_MAIN_READ_DSN", "").strip()
        or os.environ.get("SCIPAL_PG_CORPUS_DSN", "").strip()
    )
    if not dsn:
        logging.getLogger(__name__).warning(
            "SCIPAL_PG_MAIN_READ_DSN/SCIPAL_PG_CORPUS_DSN missing; falling back to core"
        )
        return core_connection()
    return pg_connection(dsn)


def corpus_connection():
    """Read-only corpus connection (papers/paragraphs/sentences/embeddings)."""
    dsn = os.environ.get("SCIPAL_PG_CORPUS_DSN", "").strip()
    if not dsn:
        dsn = os.environ.get("SCIPAL_PG_MAIN_READ_DSN", "").strip()
    if not dsn:
        raise RuntimeError("SCIPAL_PG_CORPUS_DSN is not configured")
    return pg_connection(dsn)


def ingest_connection():
    """Ingest connection: corpus writes, never business-core writes."""
    dsn = os.environ.get("SCIPAL_PG_INGEST_DSN", "").strip()
    if not dsn:
        dsn = os.environ.get("SCIPAL_PG_CORPUS_DSN", "").strip()
    if not dsn:
        raise RuntimeError("SCIPAL_PG_INGEST_DSN/SCIPAL_PG_CORPUS_DSN is not configured")
    return pg_connection(dsn)


def admin_connection():
    """Admin connection for identity/migration writes in scipal_core."""
    dsn = os.environ.get("SCIPAL_PG_ADMIN_DSN", "").strip()
    if not dsn:
        dsn = os.environ.get("SCIPAL_CORE_DSN", "").strip()
    if not dsn:
        raise RuntimeError("SCIPAL_PG_ADMIN_DSN/SCIPAL_CORE_DSN is not configured")
    return pg_connection(dsn)


def owner_connection():
    """Owner connection for corpus writes (papers/ingest)."""
    dsn = (
        os.environ.get("SCIPAL_PG_OWNER_DSN", "").strip()
        or os.environ.get("SCIPAL_PG_INGEST_DSN", "").strip()
        or os.environ.get("SCIPAL_PG_CORPUS_DSN", "").strip()
    )
    if not dsn:
        raise RuntimeError("SCIPAL_PG_OWNER_DSN/SCIPAL_PG_CORPUS_DSN is not configured")
    return pg_connection(dsn)


def tenant_write_connection():
    """Tenant-writer connection: business-core only."""
    dsn = os.environ.get("SCIPAL_PG_TENANT_WRITE_DSN", "").strip()
    if not dsn:
        dsn = os.environ.get("SCIPAL_CORE_DSN", "").strip()
    if not dsn:
        raise RuntimeError("SCIPAL_PG_TENANT_WRITE_DSN/SCIPAL_CORE_DSN is not configured")
    return pg_connection(dsn)


def close_pools() -> None:
    """Close all pools (tests/shutdown)."""
    with _LOCK:
        pools = list(_POOLS.values())
        _POOLS.clear()
    for pool in pools:
        try:
            pool.close()
        except Exception:  # noqa: BLE001
            pass


def pool_status() -> dict:
    """Return lightweight pool metrics for health/diagnostics."""
    out = {}
    for dsn, pool in list(_POOLS.items()):
        try:
            out["scipal"] = {
                "min_size": pool.min_size,
                "max_size": pool.max_size,
                "size": pool.get_stats().get("pool_size"),
                "available": pool.get_stats().get("pool_available"),
                "requests_waiting": pool.get_stats().get("requests_waiting"),
            }
        except Exception:  # noqa: BLE001
            out["scipal"] = {"error": "status unavailable"}
    return out
