"""PostgreSQL read adapter for watch (read-only phase)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from services.db.pg_pool import core_connection
from services.watch.errors import WatchStoreError
from services.watch.profile_config import normalize_profile_row

# Backward-compatible alias used by tests and older callers.
pg_connection = core_connection
from services.db.tenant_pilot import set_search_path


def _pg():
    try:
        pg = pg_connection()
    except Exception as exc:
        raise WatchStoreError(
            "watch requires PostgreSQL; set SCIPAL_CORE_DSN/SCIPAL_PG_DSN "
            "and apply the deploy/sql migrations"
        ) from exc
    set_search_path(pg, "watch")
    return pg


def enabled() -> bool:
    return os.environ.get("SCIPAL_WATCH_BACKEND", "").strip().lower() in {
        "postgres", "postgresql", "pg", "1", "true"
    }


def list_profiles(
    owner: Optional[str] = None,
    workspace_id: Optional[str] = None,
) -> List[Dict]:
    pg = _pg()
    try:
        clauses = []
        args = []
        if owner:
            clauses.append("owner = %s")
            args.append(owner)
        if workspace_id:
            clauses.append("workspace_id = %s")
            args.append(workspace_id)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = pg.execute(
            f"SELECT * FROM watch_profiles{where} ORDER BY id", args
        ).fetchall()
        return [normalize_profile_row(dict(row)) for row in rows]
    finally:
        pg.close()


def get_profile(
    profile_id: int,
    owner: Optional[str] = None,
    workspace_id: Optional[str] = None,
) -> Optional[Dict]:
    pg = _pg()
    try:
        row = pg.execute(
            "SELECT * FROM watch_profiles WHERE id = %s", (profile_id,)
        ).fetchone()
        if row:
            if owner and (row["owner"] or "default") != owner:
                return None
            if workspace_id and (row["workspace_id"] or "ws_default") != workspace_id:
                return None
        return normalize_profile_row(dict(row)) if row else None
    finally:
        pg.close()


def list_runs(profile_id: int, limit: int = 20) -> List[Dict]:
    pg = _pg()
    try:
        rows = pg.execute(
            "SELECT * FROM watch_runs WHERE profile_id = %s ORDER BY id DESC LIMIT %s",
            (profile_id, max(1, limit)),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        pg.close()


def get_run(run_id: int) -> Optional[Dict]:
    pg = _pg()
    try:
        row = pg.execute("SELECT * FROM watch_runs WHERE id = %s", (run_id,)).fetchone()
        return dict(row) if row else None
    finally:
        pg.close()


def list_items(run_id: int) -> List[Dict]:
    pg = _pg()
    try:
        rows = pg.execute(
            "SELECT * FROM watch_items WHERE run_id = %s ORDER BY id", (run_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        pg.close()
