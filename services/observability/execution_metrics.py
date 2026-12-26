"""E4 execution metrics, SLO evaluation and trace correlation."""

from __future__ import annotations

import json
import logging
import math
import os
import threading
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services.observability.tracing import current_trace_id

logger = logging.getLogger(__name__)
METRICS_PATH_ENV = "SCIPAL_EXECUTION_METRICS_PATH"
SUCCESS_SLO_ENV = "SCIPAL_SLO_EXECUTION_SUCCESS_RATE"
P95_SLO_ENV = "SCIPAL_SLO_EXECUTION_P95_MS"

_LOCK = threading.Lock()
_TOTAL = 0
_STATUSES: Counter[str] = Counter()
_BY_KIND: Counter[str] = Counter()
_DURATIONS: list[float] = []
_RESOURCES: dict[str, float] = {}

SUCCESS_STATUSES = {"ok", "succeeded", "completed", "passed"}
FAILURE_STATUSES = {"failed", "error", "timeout", "rejected"}
CANCELLED_STATUSES = {"cancelled", "canceled", "skipped"}


def reset_execution_metrics() -> None:
    with _LOCK:
        _TOTAL = 0
        _STATUSES.clear()
        _BY_KIND.clear()
        _DURATIONS.clear()
        _RESOURCES.clear()
        globals()["_TOTAL"] = 0


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default


def _percentile(values: list[float], ratio: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(ratio * len(ordered)) - 1))
    return round(ordered[index], 3)


def _status_group(status: str) -> str:
    value = str(status or "").strip().lower()
    if value in SUCCESS_STATUSES:
        return "succeeded"
    if value in FAILURE_STATUSES:
        return "failed"
    if value in CANCELLED_STATUSES:
        return "cancelled"
    return "unknown"


def _persist(event: dict[str, Any]) -> None:
    raw = os.environ.get(METRICS_PATH_ENV, "").strip()
    if not raw:
        return
    try:
        target = Path(raw)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    except Exception:  # noqa: BLE001 - metrics must not break execution
        logger.warning("failed to persist execution metric", exc_info=True)


def record_execution(
    *,
    kind: str,
    status: str,
    duration_ms: float,
    task_id: str = "",
    run_id: str = "",
    plugin_id: str = "",
    workspace_id: str = "",
    resource: dict[str, float] | None = None,
    attributes: dict[str, Any] | None = None,
) -> None:
    """Record one execution observation; never raises into the caller."""
    global _TOTAL
    try:
        duration = max(0.0, float(duration_ms or 0.0))
        event = {
            "ts": time.time(),
            "kind": str(kind or "unknown"),
            "status": str(status or "unknown"),
            "duration_ms": duration,
            "task_id": str(task_id or ""),
            "run_id": str(run_id or ""),
            "plugin_id": str(plugin_id or ""),
            "workspace_id": str(workspace_id or ""),
            "trace_id": current_trace_id(),
            "resource": {str(k): float(v) for k, v in (resource or {}).items()},
            "attributes": dict(attributes or {}),
        }
        with _LOCK:
            _TOTAL += 1
            _STATUSES[_status_group(status)] += 1
            _BY_KIND[str(kind or "unknown")] += 1
            _DURATIONS.append(duration)
            for key, value in (resource or {}).items():
                _RESOURCES[str(key)] = _RESOURCES.get(str(key), 0.0) + float(value)
        _persist(event)
    except Exception:  # noqa: BLE001
        logger.warning("failed to record execution metric", exc_info=True)


def execution_metrics() -> dict[str, Any]:
    with _LOCK:
        total = _TOTAL
        statuses = dict(_STATUSES)
        by_kind = dict(_BY_KIND)
        durations = list(_DURATIONS)
        resources = dict(_RESOURCES)
    succeeded = statuses.get("succeeded", 0)
    failed = statuses.get("failed", 0)
    return {
        "total": total,
        "succeeded": succeeded,
        "failed": failed,
        "cancelled": statuses.get("cancelled", 0),
        "success_rate": round(succeeded / total, 4) if total else 0.0,
        "failure_rate": round(failed / total, 4) if total else 0.0,
        "latency_ms": {
            "p50": _percentile(durations, 0.50),
            "p95": _percentile(durations, 0.95),
            "p99": _percentile(durations, 0.99),
            "max": round(max(durations), 3) if durations else 0.0,
        },
        "by_kind": by_kind,
        "resources": resources,
    }


def evaluate_slos(metrics: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    current = execution_metrics() if metrics is None else metrics
    success_target = _env_float(SUCCESS_SLO_ENV, 0.99)
    p95_target = _env_float(P95_SLO_ENV, 5000.0)
    total = int(current.get("total") or 0)
    return [
        {
            "slo": "execution.success_rate",
            "target": success_target,
            "actual": current.get("success_rate", 0.0),
            "ok": True if total == 0 else current.get("success_rate", 0.0) >= success_target,
            "insufficient_data": total == 0,
        },
        {
            "slo": "execution.p95_latency_ms",
            "target": p95_target,
            "actual": (current.get("latency_ms") or {}).get("p95", 0.0),
            "ok": True if total == 0 else (current.get("latency_ms") or {}).get("p95", 0.0) <= p95_target,
            "insufficient_data": total == 0,
        },
    ]


def execution_alerts() -> list[dict[str, Any]]:
    return [{
        "rule": "execution_slo",
        "severity": "warning",
        "summary": f"SLO breach: {item['slo']}",
        "slo": item["slo"],
        "target": item["target"],
        "actual": item["actual"],
    } for item in evaluate_slos() if not item["ok"]]
