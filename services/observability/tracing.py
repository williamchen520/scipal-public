"""Boundary tracing for codegraph runtime evidence.

Writes JSONL as the local buffer. When SCIPAL_TRACE_DSN is configured, it also
enqueues a best-effort async copy to the independent trace database.

Environment:
  SCIPAL_CODEGRAPH_TRACE=/path/runtime.jsonl
"""
from __future__ import annotations

import contextvars
import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from contextlib import contextmanager
from typing import Any

_LOCK = threading.Lock()
_CURRENT_TRACE: contextvars.ContextVar[str] = contextvars.ContextVar("codegraph_trace", default="")
_CURRENT_SPAN: contextvars.ContextVar[str] = contextvars.ContextVar("codegraph_span", default="")


def current_trace_id() -> str:
    return _CURRENT_TRACE.get()


def current_span_id() -> str:
    return _CURRENT_SPAN.get()


def trace_path() -> Path:
    raw = os.environ.get("SCIPAL_CODEGRAPH_TRACE", "").strip()
    if raw:
        return Path(raw).expanduser()
    return Path(__file__).resolve().parents[2] / "logs" / "codegraph" / "runtime.jsonl"


def _enabled() -> bool:
    return bool(os.environ.get("SCIPAL_CODEGRAPH_TRACE", "").strip())


@contextmanager
def span(
    name: str,
    kind: str = "service",
    attributes: dict[str, Any] | None = None,
    *,
    task_id: str = "",
    run_id: str = "",
):
    """Emit one service/DB span; no-op when tracing is disabled."""
    if not _enabled():
        yield
        return
    trace_id = _CURRENT_TRACE.get() or uuid.uuid4().hex
    parent_span_id = _CURRENT_SPAN.get()
    span_id = uuid.uuid4().hex[:16]
    span_token = _CURRENT_SPAN.set(span_id)
    started = time.perf_counter()
    status = "ok"
    error = ""
    try:
        yield
    except Exception as exc:
        status = "error"
        error = str(exc)[:200]
        raise
    finally:
        event = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "kind": kind,
            "trace_id": trace_id,
            "span_id": span_id,
            "parent_span_id": parent_span_id or None,
            "name": name,
            "status": status,
            "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            "task_id": task_id,
            "run_id": run_id,
        }
        if attributes:
            event["attributes"] = attributes
        if error:
            event["error"] = error
        emit(event)
        _CURRENT_SPAN.reset(span_token)


def emit(event: dict[str, Any]) -> None:
    path = trace_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
        with _LOCK, path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line + "\n")
        try:
            from services.observability import trace_store

            trace_store.enqueue(event)
        except Exception:
            pass
    except Exception:
        # Tracing must never break the request.
        pass


def _install_db_span_factory() -> None:
    from services.db import pg_pool

    pg_pool.set_span_factory(span)


_install_db_span_factory()


def register_tracing(app) -> None:
    from flask import g, request

    @app.before_request
    def _trace_start():
        if not os.environ.get("SCIPAL_CODEGRAPH_TRACE", "").strip():
            return None
        g.codegraph_trace_id = request.headers.get("X-Trace-Id") or uuid.uuid4().hex
        _CURRENT_TRACE.set(g.codegraph_trace_id)
        g.codegraph_span_id = uuid.uuid4().hex[:16]
        g.codegraph_span_token = _CURRENT_SPAN.set(g.codegraph_span_id)
        g.codegraph_start = time.perf_counter()
        return None

    @app.after_request
    def _trace_end(response):
        if not os.environ.get("SCIPAL_CODEGRAPH_TRACE", "").strip():
            return response
        start = getattr(g, "codegraph_start", None)
        trace_id = getattr(g, "codegraph_trace_id", "")
        if start is None:
            return response
        token = getattr(g, "codegraph_span_token", None)
        if token is not None:
            _CURRENT_SPAN.reset(token)
        emit(
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "kind": "route",
                "trace_id": trace_id,
                "span_id": getattr(g, "codegraph_span_id", ""),
                "parent_span_id": None,
                "route": str(request.url_rule.rule) if request.url_rule else request.path,
                "endpoint": request.endpoint or "",
                "method": request.method,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - start) * 1000, 3),
            }
        )
        return response
