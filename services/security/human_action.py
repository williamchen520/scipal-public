"""Human confirmation for formal write actions.

The DSH/MCP layer must not be able to promote or publish by itself. A separate
human action token is required on the HTTP path; local CLI remains a human path.
"""
from __future__ import annotations

import hmac
import os

from flask import abort, request

from services.security.principal import current

TOKEN_ENV = "SCIPAL_HUMAN_ACTION_TOKEN"
HEADER = "X-SCIPAL-Human-Action"


def require_human_action() -> None:
    principal = current()
    if principal is not None and principal.kind == "user":
        return
    expected = os.environ.get(TOKEN_ENV, "").strip()
    if not expected:
        abort(503, description=f"{TOKEN_ENV} is not configured")
    supplied = request.headers.get(HEADER, "")
    if not supplied or not hmac.compare_digest(supplied, expected):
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
