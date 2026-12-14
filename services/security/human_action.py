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
