"""Central logging setup: one handler, redaction, request context.

5A-1 scope: establish the choke point. Replacing the remaining print() calls
is a later sub-batch; new code should use ``get_logger``.
"""

from __future__ import annotations

import contextvars
import json
import logging
import os
import re
import sys
import uuid
from datetime import datetime, timezone

REQUEST_ID = contextvars.ContextVar("scipal_request_id", default="")
WORKSPACE_ID = contextvars.ContextVar("scipal_workspace_id", default="")

_SECRET_PATTERNS = (
    re.compile(r"(?i)(authorization|api[_-]?key|access[_-]?token|token|secret|password)\s*[:=]\s*(?:bearer\s+)?['\"]?([^\s'\",;]+)"),
    re.compile(r"(?i)(postgres(?:ql)?|mysql|redis)://[^\s]+"),
    re.compile(r"(?i)\bDSN\s*[:=]\s*[^\s,;]+"),
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
)


def redact(text: str) -> str:
    """Remove credentials, DSNs, and email addresses from one log line."""
    value = str(text)
    value = _SECRET_PATTERNS[0].sub(lambda m: f"{m.group(1)}=***", value)
    value = _SECRET_PATTERNS[1].sub("***", value)
    value = _SECRET_PATTERNS[2].sub("DSN=***", value)
    value = _SECRET_PATTERNS[3].sub("***@***", value)
    return value


class RedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        return True


class RequestContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = REQUEST_ID.get()
        record.workspace_id = WORKSPACE_ID.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", ""),
            "workspace_id": getattr(record, "workspace_id", ""),
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else ""
        return json.dumps(payload, ensure_ascii=False)


_configured = False


def configure_logging(level: str | None = None) -> logging.Logger:
    """Attach exactly one redacting JSON handler to the root logger."""
    global _configured
    root = logging.getLogger()
    if _configured:
        return root
    root.setLevel((level or os.environ.get("SCIPAL_LOG_LEVEL") or "INFO").upper())
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestContextFilter())
    handler.addFilter(RedactionFilter())
    root.handlers[:] = [handler]
    _configured = True
    return root


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def init_request_context(app) -> None:
    """Generate/propagate X-Request-ID and expose it to logs."""
    from flask import g, request

    @app.before_request
    def _bind_request_context() -> None:
        incoming = (request.headers.get("X-Request-ID") or "").strip()
        request_id = incoming[:128] if incoming else f"req_{uuid.uuid4().hex}"
        g.request_id = request_id
        REQUEST_ID.set(request_id)
        WORKSPACE_ID.set((request.headers.get("X-SCIPAL-Workspace-Id") or "").strip() or "ws_default")

    @app.after_request
    def _request_id_header(response):
        response.headers["X-Request-ID"] = getattr(g, "request_id", REQUEST_ID.get())
        return response

    @app.teardown_request
    def _reset_request_context(_exc) -> None:
        REQUEST_ID.set("")
        WORKSPACE_ID.set("")
