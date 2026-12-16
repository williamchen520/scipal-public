"""Human confirmation for formal write actions.

The DSH/MCP layer must not be able to promote or publish by itself. A separate
human action token is required on the HTTP path; local CLI remains a human path.
"""
from __future__ import annotations

import hmac
import logging
import os

from flask import abort, request

from services.security.principal import current

TOKEN_ENV = "SCIPAL_HUMAN_ACTION_TOKEN"
HEADER = "X-SCIPAL-Human-Action"
logger = logging.getLogger(__name__)


def _audit_denial(reason: str) -> None:
    """Best-effort audit for rejected human-action attempts."""
    try:
        from services.db.pg_pool import core_connection
        from services.governance.audit import append_audit, new_event

        principal = current()
        workspace_id = getattr(principal, "workspace_id", "") or "ws_default"
        actor_id = getattr(principal, "user_id", "") or "anonymous"
        with core_connection() as pg:
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="security",
                aggregate_id=request.path[:200],
                action="human_action_denied",
                result="denied",
                actor_id=actor_id,
                after={
                    "method": request.method,
                    "path": request.path[:500],
                    "reason": reason,
                },
                reason=reason,
            ))
            pg.commit()
    except Exception:  # noqa: BLE001 - must not turn a denial into a server error
        logger.warning("failed to audit denied human action", exc_info=True)


def require_human_action() -> None:
    principal = current()
    if principal is not None and principal.kind == "user":
        return
    expected = os.environ.get(TOKEN_ENV, "").strip()
    if not expected:
        _audit_denial("human_action_token_not_configured")
        abort(503, description=f"{TOKEN_ENV} is not configured")
    supplied = request.headers.get(HEADER, "")
    if not supplied or not hmac.compare_digest(supplied, expected):
        _audit_denial("human_action_required")
        abort(403, description="human confirmation required")


def install_human_action_gate(app, *, path_prefix: str, methods: tuple[str, ...] = ("PUT",)) -> None:
    """Install a narrow route-level human gate in the core app.

    Plugins must not import core internals; the core app layer owns this
    policy hook and applies it to plugin routes by path prefix.
    """
    blocked = {method.upper() for method in methods}

    @app.before_request
    def _human_action_gate():
        if request.method in blocked and request.path.startswith(path_prefix):
            require_human_action()
