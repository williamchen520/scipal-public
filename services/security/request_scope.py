"""Resolve the subject and workspace that own request-created async tasks."""

from __future__ import annotations

from typing import Optional, Tuple

from services.security.principal import current


def current_actor_scope(db_path=None) -> Tuple[Optional[str], Optional[str]]:
    """Return ``(owner, workspace_id)`` for the current request.

    Authenticated requests use the bound principal.  When auth is explicitly
    disabled, local single-user mode keeps the legacy ``default``/``ws_default``
    scope (and still prefers an interactive session when one exists).  When
    auth is required and no principal is bound, return ``(None, None)`` so
    callers fail closed instead of writing an unowned/shared task.
    """
    from services.security.enforcement import auth_required

    principal = current()
    if principal is not None:
        workspace = principal.workspace_id or None
        try:
            from services.tenancy.web import resolve_workspace

            workspace = resolve_workspace(db_path=db_path) or workspace
        except Exception:  # noqa: BLE001 - background context has no request
            pass
        return (principal.user_id or None, workspace or None)

    if auth_required():
        return (None, None)

    owner = "default"
    try:
        from flask import session

        owner = session.get("user_id") or owner
    except RuntimeError:
        pass
    workspace = "ws_default"
    try:
        from services.tenancy.web import resolve_workspace

        workspace = resolve_workspace(db_path=db_path) or workspace
    except Exception:  # noqa: BLE001 - background context has no request
        pass
    return (owner, workspace)
