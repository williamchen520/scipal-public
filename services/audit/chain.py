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
        "prev_hash,event_hash,run_id,plugin_id,correlation_id,event_version,actor_type,auth_method,"
        "object_digest,code_digest,patch_hash,parameter_digest,environment_digest,evidence_refs,"
        "gate_id,rule_id,gate_status,approval_id,approval_scope,approval_expires,checkpoint_id,"
        "parent_event_id,policy_version "
        "FROM public.audit_events WHERE workspace_id=%s ORDER BY chain_seq",
        (workspace_id,),
    ).fetchall()
    expected = GENESIS
    checked = 0
    skipped = 0
    seen_hashed = False
    for index, row in enumerate(rows):
        stored_hash = str(row.get("event_hash") or "")
        if not stored_hash:
            if seen_hashed:
                return {
                    "ok": False,
                    "workspace_id": workspace_id,
                    "events": len(rows),
                    "checked": checked,
                    "skipped_legacy": skipped,
                    "broken_at": index,
                    "event_id": str(row.get("event_id") or ""),
                    "reason": "empty_hash_after_chain_start",
                }
            skipped += 1
            continue
        seen_hashed = True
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
            event_version=int(row.get("event_version") or 1),
            actor_type=str(row.get("actor_type") or ""),
            auth_method=str(row.get("auth_method") or ""),
            object_digest=str(row.get("object_digest") or ""),
            code_digest=str(row.get("code_digest") or ""),
            patch_hash=str(row.get("patch_hash") or ""),
            parameter_digest=str(row.get("parameter_digest") or ""),
            environment_digest=str(row.get("environment_digest") or ""),
            evidence_refs=tuple(str(item) for item in (row.get("evidence_refs") or ())),
            gate_id=str(row.get("gate_id") or ""),
            rule_id=str(row.get("rule_id") or ""),
            gate_status=str(row.get("gate_status") or ""),
            approval_id=str(row.get("approval_id") or ""),
            approval_scope=str(row.get("approval_scope") or ""),
            approval_expires=_iso(row.get("approval_expires")) if row.get("approval_expires") else "",
            checkpoint_id=str(row.get("checkpoint_id") or ""),
            parent_event_id=str(row.get("parent_event_id") or ""),
            policy_version=str(row.get("policy_version") or ""),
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
