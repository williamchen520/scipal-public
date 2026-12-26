"""A7 policy decision audit fields, metrics and staged rollout flags."""

from __future__ import annotations

import logging
import os
import json
from collections import Counter
from collections import deque
from threading import Lock
import time
from typing import Any

logger = logging.getLogger(__name__)

POLICY_VERSION = "authorization-a7"
ROLLOUT_ENV = "SCIPAL_AUTHZ_ROLLOUT_MODE"
ROLLOUT_ENFORCE = "enforce"
ROLLOUT_SHADOW = "shadow"
ROLLOUT_MODES = frozenset({ROLLOUT_ENFORCE, ROLLOUT_SHADOW})
METRICS_PATH_ENV = "SCIPAL_AUTHZ_METRICS_PATH"
SHADOW_ALERT_THRESHOLD_ENV = "SCIPAL_AUTHZ_SHADOW_ALERT_THRESHOLD"
SHADOW_ALERT_WINDOW_ENV = "SCIPAL_AUTHZ_SHADOW_ALERT_WINDOW_SECONDS"

_LOCK = Lock()
_COUNTS: Counter[tuple[str, str, str]] = Counter()
_SHADOW_DENIALS: deque[float] = deque()
_ALERTED_AT: float = 0.0


def rollout_mode() -> str:
    """Explicit staging flag; unknown values fail closed to enforce."""
    raw = os.environ.get(ROLLOUT_ENV, "").strip().lower()
    if not raw:
        return ROLLOUT_ENFORCE
    if raw in ROLLOUT_MODES:
        return raw
    logger.error("invalid %s=%r; failing closed to enforce", ROLLOUT_ENV, raw)
    return ROLLOUT_ENFORCE


def reset_policy_metrics() -> None:
    global _ALERTED_AT
    with _LOCK:
        _COUNTS.clear()
        _SHADOW_DENIALS.clear()
        _ALERTED_AT = 0.0


def metrics_path() -> str:
    return os.environ.get(METRICS_PATH_ENV, "").strip()


def _int_env(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.environ.get(name, str(default))))
    except (TypeError, ValueError):
        return default


def _window_seconds() -> int:
    return _int_env(SHADOW_ALERT_WINDOW_ENV, 300, 1)


def _alert_threshold() -> int:
    return _int_env(SHADOW_ALERT_THRESHOLD_ENV, 1, 1)


def _shadow_count(now: float | None = None) -> int:
    current = time.monotonic() if now is None else now
    cutoff = current - _window_seconds()
    with _LOCK:
        while _SHADOW_DENIALS and _SHADOW_DENIALS[0] < cutoff:
            _SHADOW_DENIALS.popleft()
        return len(_SHADOW_DENIALS)


def policy_alerts() -> list[dict[str, Any]]:
    if rollout_mode() != ROLLOUT_SHADOW:
        return []
    count = _shadow_count()
    if count < _alert_threshold():
        return []
    return [{
        "rule": "authz_shadow_denials",
        "severity": "warning",
        "summary": "authorization shadow denials observed",
        "count": count,
        "window_seconds": _window_seconds(),
    }]


def _persist_decision(payload: dict[str, Any]) -> None:
    path = metrics_path()
    if not path:
        return
    try:
        from pathlib import Path

        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    except Exception:  # noqa: BLE001 - metrics persistence must not break requests
        logger.warning("failed to persist policy decision", exc_info=True)


def _persisted_total(path: str) -> int:
    if not path:
        return 0
    try:
        from pathlib import Path

        target = Path(path)
        if not target.exists():
            return 0
        return sum(1 for line in target.read_text(encoding="utf-8").splitlines() if line.strip())
    except Exception:  # noqa: BLE001
        return 0


def _emit_shadow_alert(alerts: list[dict[str, Any]]) -> None:
    if not alerts:
        return
    global _ALERTED_AT
    now = time.monotonic()
    with _LOCK:
        if now - _ALERTED_AT < _window_seconds():
            return
        _ALERTED_AT = now
    logger.error("authorization shadow denial threshold reached: %s", alerts[0])
    url = os.environ.get("SCIPAL_ALERT_WEBHOOK_URL", "").strip()
    if not url:
        return
    try:
        from services.observability.alerting import Alert, WebhookAlerter

        WebhookAlerter(url, background=False).emit(Alert(
            rule="authz_shadow_denials",
            target="authorization",
            severity="warning",
            summary="authorization shadow denials observed",
            details=alerts[0],
        ))
    except Exception:  # noqa: BLE001 - alerting must not break the request
        logger.warning("failed to emit authorization shadow alert", exc_info=True)


def policy_metrics() -> dict[str, Any]:
    with _LOCK:
        buckets = [
            {"layer": layer, "result": result, "reason": reason, "count": count}
            for (layer, result, reason), count in sorted(_COUNTS.items())
        ]
    path = metrics_path()
    return {
        "rollout_mode": rollout_mode(),
        "total": sum(item["count"] for item in buckets),
        "allowed": sum(item["count"] for item in buckets if item["result"] == "allowed"),
        "denied": sum(item["count"] for item in buckets if item["result"] == "denied"),
        "buckets": buckets,
        "shadow_denials": _shadow_count(),
        "alerts": policy_alerts(),
        "persisted_path": path,
        "persisted_total": _persisted_total(path),
    }


def record_policy_decision(
    *,
    layer: str,
    decision: Any,
    action: str,
    resource: str,
    actor_id: str = "",
    workspace_id: str = "",
    audit: bool = True,
    path: str = "",
) -> None:
    """Record every decision in metrics; emit standard audit fields when asked."""
    allowed = bool(getattr(decision, "allowed", False))
    reason = str(getattr(decision, "reason", "") or "")
    result = "allowed" if allowed else "denied"
    mode = rollout_mode()
    now = time.monotonic()
    with _LOCK:
        _COUNTS[(str(layer or "unknown"), result, reason)] += 1
        if mode == ROLLOUT_SHADOW and not allowed:
            _SHADOW_DENIALS.append(now)
    _persist_decision({
        "ts": time.time(),
        "layer": str(layer or "unknown"),
        "result": result,
        "reason": reason,
        "action": str(action or ""),
        "resource": str(resource or "")[:200],
        "actor_id": actor_id or "anonymous",
        "workspace_id": workspace_id or "ws_default",
        "rollout_mode": mode,
    })
    _emit_shadow_alert(policy_alerts())
    if not audit:
        return
    try:
        from services.db.pg_pool import core_connection
        from services.governance.audit import append_audit, new_event

        with core_connection() as pg:
            append_audit(pg, new_event(
                workspace_id=workspace_id or "ws_default",
                aggregate_type="security",
                aggregate_id=str(resource or path or "")[:200],
                action="authorization_decision",
                result=result,
                actor_id=actor_id or "anonymous",
                reason=reason,
                gate_status=result,
                rule_id=str(layer or ""),
                policy_version=POLICY_VERSION,
                metadata={
                    "action": str(action or ""),
                    "layer": str(layer or ""),
                    "rollout_mode": mode,
                    "path": str(path or "")[:500],
                },
            ))
            pg.commit()
    except Exception:  # noqa: BLE001 - auditing must not break the request
        logger.warning("failed to audit policy decision", exc_info=True)
