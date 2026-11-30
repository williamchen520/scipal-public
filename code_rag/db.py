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
