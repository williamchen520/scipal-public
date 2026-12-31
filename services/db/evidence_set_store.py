"""Server-side registry for verification evidence snapshots.

Evidence sets are issued by the server (``/api/evidence/search``) and later
resolved by id for ``/api/verify``.  Callers can no longer supply their own
evidence as the sole source of truth.  PostgreSQL is used when configured;
local/test runs without a DSN use a bounded in-process registry.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional


logger = logging.getLogger(__name__)

TTL_SECONDS = 86400.0
_MEMORY: Dict[str, tuple[float, List[Dict[str, Any]]]] = {}
_LOCK = threading.Lock()


def _dsn_configured() -> bool:
    return any(
        (os.environ.get(name) or "").strip()
        for name in ("SCIPAL_CORE_DSN", "SCIPAL_PG_DSN")
    )


def _prune_memory(now: float) -> None:
    stale = [key for key, (expires, _) in _MEMORY.items() if expires <= now]
    for key in stale:
        _MEMORY.pop(key, None)


def save(set_id: str, evidence: List[Dict[str, Any]]) -> None:
    """Persist an evidence set; keep a process-local copy as a safe fallback."""
    now = time.time()
    with _LOCK:
        _prune_memory(now)
        _MEMORY[set_id] = (now + TTL_SECONDS, evidence)
    if not _dsn_configured():
        return
    try:
        from services.db.pg_pool import core_connection

        with core_connection() as pg:
            pg.execute(
                "INSERT INTO public.verification_evidence_sets "
                "(set_id, evidence, created_at) VALUES (%s, %s::jsonb, now()) "
                "ON CONFLICT (set_id) DO NOTHING",
                (set_id, json.dumps(evidence, ensure_ascii=False)),
            )
    except Exception as exc:  # noqa: BLE001 - verification still works in-process
        logger.warning("verification evidence set persistence failed: %s", exc)


def load(set_id: str) -> Optional[List[Dict[str, Any]]]:
    if not set_id:
        return None
    if _dsn_configured():
        try:
            from services.db.pg_pool import core_connection

            pg = core_connection()
            try:
                row = pg.execute(
                    "SELECT evidence FROM public.verification_evidence_sets "
                    "WHERE set_id = %s "
                    "AND created_at > now() - make_interval(secs => %s)",
                    (set_id, TTL_SECONDS),
                ).fetchone()
            finally:
                pg.close()
            if row:
                value = row["evidence"] if isinstance(row, dict) else row[0]
                if isinstance(value, str):
                    value = json.loads(value)
                if isinstance(value, list):
                    return value
        except Exception as exc:  # noqa: BLE001 - fall back to in-process copy
            logger.warning("verification evidence set lookup failed: %s", exc)
    now = time.time()
    with _LOCK:
        _prune_memory(now)
        entry = _MEMORY.get(set_id)
        if entry and entry[0] > now:
            return entry[1]
    return None


def reset() -> None:
    """Drop in-process evidence sets (tests/administration only)."""
    with _LOCK:
        _MEMORY.clear()
