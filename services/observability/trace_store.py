"""Async batch writer for the B7 trace database.

JSONL remains the durable local buffer. This module only adds a best-effort
PostgreSQL sink; a trace DB failure must never affect business execution.
"""
from __future__ import annotations

import atexit
import json
import os
import queue
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any

QUEUE_SIZE = 10_000
BATCH_SIZE = 100
FLUSH_SECONDS = 2.0

_QUEUE: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=QUEUE_SIZE)
_STARTED = False
_STOP = threading.Event()
_LOCK = threading.Lock()
LAST_ERROR = ""


def enabled() -> bool:
    return bool(os.environ.get("SCIPAL_TRACE_DSN", "").strip())


def _status(value: Any) -> str:
    if isinstance(value, int):
        return "ok" if value < 400 else "error"
    text = str(value or "").lower()
    return text if text in {"ok", "error", "cancelled"} else "ok"


def _kind(value: Any) -> str:
    text = str(value or "").lower()
    if text in {"http", "tool", "service", "task"}:
        return text
    if text == "route":
        return "http"
    return "service"


def row(event: dict[str, Any]) -> dict[str, Any]:
    ts = str(event.get("ts") or datetime.now(timezone.utc).isoformat())
    started = datetime.fromisoformat(ts)
    trace_id = str(event.get("trace_id") or "")
    span_id = str(event.get("span_id") or uuid.uuid4().hex[:16])
    return {
        "event_id": str(event.get("event_id") or span_id or uuid.uuid4().hex),
        "trace_id": trace_id,
        "span_id": span_id,
        "parent_span_id": event.get("parent_span_id"),
        "task_id": event.get("task_id"),
        "run_id": event.get("run_id"),
        "service": str(event.get("service") or os.environ.get("SCIPAL_TRACE_SERVICE", "scipal")),
        "name": str(event.get("name") or event.get("route") or event.get("endpoint") or "unknown"),
        "kind": _kind(event.get("kind")),
        "status": _status(event.get("status")),
        "started_at": started,
        "duration_ms": int(event["duration_ms"]) if event.get("duration_ms") is not None else None,
        "attributes": json.dumps(event.get("attributes") or {}, ensure_ascii=False),
    }


def _worker() -> None:
    from services.db.pg_pool import pg_connection

    dsn = os.environ.get("SCIPAL_TRACE_DSN", "").strip()
    batch: list[dict[str, Any]] = []
    while not _STOP.is_set():
        try:
            item = _QUEUE.get(timeout=FLUSH_SECONDS)
            batch.append(item)
        except queue.Empty:
            pass
        while len(batch) < BATCH_SIZE:
            try:
                batch.append(_QUEUE.get_nowait())
            except queue.Empty:
                break
        if not batch:
            continue
        try:
            with pg_connection(dsn) as conn:
                with conn.cursor() as cur:
                    cur.executemany(
                        "INSERT INTO trace_events "
                        "(event_id,trace_id,span_id,parent_span_id,task_id,run_id,service,name,kind,status,started_at,duration_ms,attributes) "
                        "VALUES (%(event_id)s,%(trace_id)s,%(span_id)s,%(parent_span_id)s,%(task_id)s,%(run_id)s,"
                        "%(service)s,%(name)s,%(kind)s,%(status)s,%(started_at)s,%(duration_ms)s,%(attributes)s::jsonb) "
                        "ON CONFLICT (event_id, started_at) DO NOTHING",
                        batch,
                    )
                conn.commit()
        except Exception as exc:  # noqa: BLE001
            globals()["LAST_ERROR"] = f"{type(exc).__name__}: {exc}"[:500]
        batch.clear()


def start() -> None:
    global _STARTED
    if _STARTED or not enabled():
        return
    with _LOCK:
        if _STARTED:
            return
        _STARTED = True
        thread = threading.Thread(target=_worker, name="trace-writer", daemon=True)
        thread.start()


def enqueue(event: dict[str, Any]) -> None:
    if not enabled():
        return
    start()
    try:
        _QUEUE.put_nowait(row(event))
    except queue.Full:
        pass


def flush(timeout: float = 5.0) -> None:
    if not _STARTED:
        return
    deadline = time.time() + timeout
    while not _QUEUE.empty() and time.time() < deadline:
        time.sleep(0.05)


def stop() -> None:
    _STOP.set()
    flush()


atexit.register(stop)
