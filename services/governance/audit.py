"""Unified audit envelope for cross-context events (M4a)."""
from __future__ import annotations

import json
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


def append_audit(conn, event: AuditEvent) -> None:
    """Insert the event in the caller's transaction; never commit here."""
    conn.execute(
        """INSERT INTO public.audit_events
           (event_id,workspace_id,aggregate_type,aggregate_id,action,result,actor_id,
            before_json,after_json,reason,evidence_root_id,batch_op_id,task_id,metadata,created_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s,%s,%s::jsonb,%s)""",
        (
            event.event_id, event.workspace_id, event.aggregate_type, event.aggregate_id,
            event.action, event.result, event.actor_id,
            json.dumps(event.before, ensure_ascii=False), json.dumps(event.after, ensure_ascii=False),
            event.reason, event.evidence_root_id,
            event.batch_op_id or None, event.task_id or None,
            json.dumps(event.metadata, ensure_ascii=False), event.created_at,
        ),
    )
