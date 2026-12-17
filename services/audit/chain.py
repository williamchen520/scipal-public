"""Verify the HMAC chain of the unified audit_events table (LOG-09)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from services.governance.audit import AuditEvent, GENESIS, event_hash


def _iso(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value or "")


def verify_workspace(conn, workspace_id: str) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT event_id,workspace_id,aggregate_type,aggregate_id,action,result,actor_id,"
        "before_json,after_json,reason,evidence_root_id,batch_op_id,task_id,metadata,created_at,"
        "prev_hash,event_hash,run_id,plugin_id,correlation_id "
        "FROM public.audit_events WHERE workspace_id=%s ORDER BY created_at,event_id",
        (workspace_id,),
    ).fetchall()
    expected = GENESIS
    checked = 0
    skipped = 0
    for index, row in enumerate(rows):
        stored_hash = str(row.get("event_hash") or "")
        if not stored_hash:
            skipped += 1
            continue
        event = AuditEvent(
            event_id=str(row["event_id"]),
            workspace_id=str(row["workspace_id"]),
            aggregate_type=str(row["aggregate_type"]),
            aggregate_id=str(row["aggregate_id"]),
            action=str(row["action"]),
            result=str(row["result"]),
            actor_id=str(row["actor_id"]),
            before=row.get("before_json") or {},
            after=row.get("after_json") or {},
            reason=str(row.get("reason") or ""),
            evidence_root_id=str(row.get("evidence_root_id") or ""),
            batch_op_id=str(row.get("batch_op_id") or ""),
            task_id=str(row.get("task_id") or ""),
            metadata=row.get("metadata") or {},
            run_id=str(row.get("run_id") or ""),
            plugin_id=str(row.get("plugin_id") or ""),
            correlation_id=str(row.get("correlation_id") or ""),
            created_at=_iso(row.get("created_at")),
        )
        actual = event_hash(event, expected)
        if str(row.get("prev_hash") or "") != expected or stored_hash != actual:
            return {
                "ok": False,
                "workspace_id": workspace_id,
                "events": len(rows),
                "checked": checked,
                "skipped_legacy": skipped,
                "broken_at": index,
                "event_id": event.event_id,
            }
        expected = stored_hash
        checked += 1
    return {
        "ok": True,
        "workspace_id": workspace_id,
        "events": len(rows),
        "checked": checked,
        "skipped_legacy": skipped,
        "head": expected,
    }
