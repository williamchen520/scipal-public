"""Request-scoped workspace resolution and scoped-table migration."""

from __future__ import annotations

import os
import sqlite3

from flask import request, session

from services.security.principal import current as current_principal

from .service import DATABASE_PATH, DEFAULT_WORKSPACE_ID, authorize, list_workspaces

def _sql_ident(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


SCOPED_TABLES = ("papers", "notes", "favorites")


def auth_required() -> bool:
    raw = os.environ.get("SCIPAL_AUTH_REQUIRED", "").strip().lower()
    if not raw:
        return True
    return raw in {"1", "true", "yes", "on"}


def ensure_workspace_scoping(conn: sqlite3.Connection) -> None:
    """Add workspace_id to legacy tables without rewriting their rows."""
    tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    changed = False
    for table in SCOPED_TABLES:
        if table not in tables:
            continue
        columns = {row[1] for row in conn.execute(f"PRAGMA table_info({_sql_ident(table)})")}
        if "workspace_id" not in columns:
            conn.execute(
                f"ALTER TABLE {_sql_ident(table)} ADD COLUMN workspace_id TEXT DEFAULT '{DEFAULT_WORKSPACE_ID}'"  # sql_guard: allow
            )
            changed = True
    if changed:
        conn.commit()


def resolve_workspace(*, default: str | None = None, db_path=DATABASE_PATH) -> str | None:
    """Return the active workspace for this request.

    Single-user deployments keep working without a session: when
    SCIPAL_AUTH_REQUIRED is unset the default workspace is used.
    """
    principal = current_principal()
    if principal is not None:
        requested = request.headers.get("X-SciPal-Workspace")
        if requested and authorize(principal.user_id, requested, "read_workspace", db_path=db_path):
            return requested
        return principal.workspace_id or default or DEFAULT_WORKSPACE_ID
    user_id = session.get("user_id")
    if not user_id:
        return None if auth_required() else (default or DEFAULT_WORKSPACE_ID)
    requested = session.get("workspace_id") or request.headers.get("X-SciPal-Workspace")
    if requested and authorize(user_id, requested, "read_workspace", db_path=db_path):
        session["workspace_id"] = requested
        return requested
    workspaces = list_workspaces(user_id, db_path=db_path)
    if not workspaces:
        return None
    workspace_id = workspaces[0]["workspace_id"]
    session["workspace_id"] = workspace_id
    return workspace_id
