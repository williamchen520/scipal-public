"""Unified audit envelope for cross-context events (M4a)."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class AuditEvent:
    event_id: str
    workspace_id: str
    aggregate_type: str
    aggregate_id: str
    action: str
    result: str
    actor_id: str
    before: dict[str, Any] = field(default_factory=dict)
    after: dict[str, Any] = field(default_factory=dict)
    reason: str = ""
    evidence_root_id: str = ""
    batch_op_id: str = ""
    task_id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def new_event(
    *,
    workspace_id: str,
    aggregate_type: str,
    aggregate_id: str,
    action: str,
    result: str,
    actor_id: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    reason: str = "",
    evidence_root_id: str = "",
    batch_op_id: str = "",
    task_id: str = "",
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    return AuditEvent(
        event_id=str(uuid.uuid4()),
        workspace_id=workspace_id,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        action=action,
        result=result,
        actor_id=actor_id,
        before=dict(before or {}),
        after=dict(after or {}),
        reason=reason,
        evidence_root_id=evidence_root_id,
        batch_op_id=batch_op_id,
        task_id=task_id,
        metadata=dict(metadata or {}),
    )


GENESIS = "0" * 64


def _audit_key() -> bytes:
    value = os.environ.get("SCIPAL_AUDIT_HMAC_KEY", "").strip()
    if not value:
        if os.environ.get("SCIPAL_ENV", "").strip().lower() in {"prod", "production"}:
            raise RuntimeError("SCIPAL_AUDIT_HMAC_KEY is required in production")
        value = "dev-only-audit-key-change-me"
    return value.encode("utf-8")


def _canonical(event: AuditEvent, prev_hash: str) -> str:
    body = {
        "event_id": event.event_id,
        "workspace_id": event.workspace_id,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "action": event.action,
        "result": event.result,
        "actor_id": event.actor_id,
        "before": event.before,
        "after": event.after,
        "reason": event.reason,
        "evidence_root_id": event.evidence_root_id,
        "batch_op_id": event.batch_op_id,
        "task_id": event.task_id,
        "metadata": event.metadata,
        "created_at": event.created_at,
        "prev_hash": prev_hash,
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def event_hash(event: AuditEvent, prev_hash: str) -> str:
    message = (prev_hash + _canonical(event, prev_hash)).encode("utf-8")
    return hmac.new(_audit_key(), message, hashlib.sha256).hexdigest()


def append_audit(conn, event: AuditEvent) -> None:
    """Insert the event in the caller's transaction; never commit here."""
    last = conn.execute(
        "SELECT event_hash FROM public.audit_events "
        "WHERE workspace_id=%s AND event_hash<>'' "
        "ORDER BY created_at DESC, event_id DESC LIMIT 1",
        (event.workspace_id,),
    ).fetchone()
    prev_hash = str(last["event_hash"]) if last else GENESIS
    digest = event_hash(event, prev_hash)
    conn.execute(
        """INSERT INTO public.audit_events
           (event_id,workspace_id,aggregate_type,aggregate_id,action,result,actor_id,
            before_json,after_json,reason,evidence_root_id,batch_op_id,task_id,metadata,created_at,
            prev_hash,event_hash)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s,%s,%s::jsonb,%s,%s,%s)""",
        (
            event.event_id, event.workspace_id, event.aggregate_type, event.aggregate_id,
            event.action, event.result, event.actor_id,
            json.dumps(event.before, ensure_ascii=False), json.dumps(event.after, ensure_ascii=False),
            event.reason, event.evidence_root_id,
            event.batch_op_id or None, event.task_id or None,
            json.dumps(event.metadata, ensure_ascii=False), event.created_at,
            prev_hash, digest,
        ),
    )
