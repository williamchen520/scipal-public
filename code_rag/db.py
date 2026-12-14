"""Local PostgreSQL pool for the standalone code_rag service.

code_rag must not import services.* (architecture boundary), so it keeps its
own small pool instead of using services.db.pg_pool.
"""
from __future__ import annotations

import atexit
import threading

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

_POOLS: dict[str, ConnectionPool] = {}
_LOCK = threading.Lock()


def _close_pools() -> None:
    with _LOCK:
        pools = list(_POOLS.values())
        _POOLS.clear()
    for pool in pools:
        try:
            pool.close()
        except Exception:  # noqa: BLE001
            pass


atexit.register(_close_pools)


class _Lease:
    """Raw pooled lease for callers that manage close() themselves."""

    def __init__(self, pool, conn):
        self._pool = pool
        self._conn = conn
        self._closed = False

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._pool.putconn(self._conn)


def lease(dsn: str):
    """Return a raw pooled connection; caller must close() it."""
    if not dsn:
        raise RuntimeError("code_rag DSN is not configured")
    with _LOCK:
        pool = _POOLS.get(dsn)
        if pool is None:
            pool = ConnectionPool(
                conninfo=dsn,
                min_size=0,
                max_size=5,
                timeout=5,
                kwargs={"row_factory": dict_row},
                name="scipal-code-rag",
                open=True,
            )
            _POOLS[dsn] = pool
    return _Lease(pool, pool.getconn())


def connection(dsn: str):
    """Return a pooled connection context manager with dict rows."""
    if not dsn:
        raise RuntimeError("code_rag DSN is not configured")
    with _LOCK:
        pool = _POOLS.get(dsn)
        if pool is None:
            pool = ConnectionPool(
                conninfo=dsn,
                min_size=0,
                max_size=5,
                timeout=5,
                kwargs={"row_factory": dict_row},
                name="scipal-code-rag",
                open=True,
            )
            _POOLS[dsn] = pool
    return pool.connection()
