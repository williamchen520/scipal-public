"""Unified audit envelope for cross-context events (M4a)."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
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
    run_id: str = ""
    plugin_id: str = ""
    correlation_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    event_version: int = 1
    actor_type: str = ""
    auth_method: str = ""
    object_digest: str = ""
    code_digest: str = ""
    patch_hash: str = ""
    parameter_digest: str = ""
    environment_digest: str = ""
    evidence_refs: tuple[str, ...] = ()
    gate_id: str = ""
    rule_id: str = ""
    gate_status: str = ""
    approval_id: str = ""
    approval_scope: str = ""
    approval_expires: str = ""
    checkpoint_id: str = ""
    parent_event_id: str = ""
    policy_version: str = ""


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
    run_id: str = "",
    plugin_id: str = "",
    correlation_id: str = "",
    event_version: int = 2,
    actor_type: str = "",
    auth_method: str = "",
    object_digest: str = "",
    code_digest: str = "",
    patch_hash: str = "",
    parameter_digest: str = "",
    environment_digest: str = "",
    evidence_refs: tuple[str, ...] | list[str] = (),
    gate_id: str = "",
    rule_id: str = "",
    gate_status: str = "",
    approval_id: str = "",
    approval_scope: str = "",
    approval_expires: str = "",
    checkpoint_id: str = "",
    parent_event_id: str = "",
    policy_version: str = "",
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
        run_id=run_id,
        plugin_id=plugin_id,
        correlation_id=correlation_id or task_id or run_id,
        event_version=event_version,
        actor_type=actor_type,
        auth_method=auth_method,
        object_digest=object_digest,
        code_digest=code_digest,
        patch_hash=patch_hash,
        parameter_digest=parameter_digest,
        environment_digest=environment_digest,
        evidence_refs=tuple(str(item) for item in evidence_refs),
        gate_id=gate_id,
        rule_id=rule_id,
        gate_status=gate_status,
        approval_id=approval_id,
        approval_scope=approval_scope,
        approval_expires=approval_expires,
        checkpoint_id=checkpoint_id,
        parent_event_id=parent_event_id,
        policy_version=policy_version,
    )


GENESIS = "0" * 64
LOGGER = logging.getLogger(__name__)
_DEV_AUDIT_KEY: bytes | None = None
_DEV_AUDIT_KEY_WARNED = False


def _production_mode() -> bool:
    scipal_env = os.environ.get("SCIPAL_ENV", "").strip().lower()
    app_mode = os.environ.get("APP_MODE", "").strip().lower()
    return scipal_env in {"prod", "production"} or app_mode in {
        "prod", "prod_mode", "production",
    }


def _audit_key() -> bytes:
    value = os.environ.get("SCIPAL_AUDIT_HMAC_KEY", "").strip()
    if not value:
        if _production_mode():
            raise RuntimeError("SCIPAL_AUDIT_HMAC_KEY is required in production")
        global _DEV_AUDIT_KEY, _DEV_AUDIT_KEY_WARNED
        if _DEV_AUDIT_KEY is None:
            _DEV_AUDIT_KEY = secrets.token_bytes(32)
        if not _DEV_AUDIT_KEY_WARNED:
            LOGGER.warning(
                "SCIPAL_AUDIT_HMAC_KEY is not configured; using a process-local random development key"
            )
            _DEV_AUDIT_KEY_WARNED = True
        return _DEV_AUDIT_KEY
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
    if event.run_id or event.plugin_id or event.correlation_id:
        body["run_id"] = event.run_id
        body["plugin_id"] = event.plugin_id
        body["correlation_id"] = event.correlation_id
    if event.event_version >= 2:
        body.update({
            "event_version": event.event_version,
            "actor_type": event.actor_type,
            "auth_method": event.auth_method,
            "object_digest": event.object_digest,
            "code_digest": event.code_digest,
            "patch_hash": event.patch_hash,
            "parameter_digest": event.parameter_digest,
            "environment_digest": event.environment_digest,
            "evidence_refs": list(event.evidence_refs),
            "gate_id": event.gate_id,
            "rule_id": event.rule_id,
            "gate_status": event.gate_status,
            "approval_id": event.approval_id,
            "approval_scope": event.approval_scope,
            "approval_expires": event.approval_expires or None,
            "checkpoint_id": event.checkpoint_id,
            "parent_event_id": event.parent_event_id,
            "policy_version": event.policy_version,
        })
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def event_hash(event: AuditEvent, prev_hash: str) -> str:
    message = (prev_hash + _canonical(event, prev_hash)).encode("utf-8")
    return hmac.new(_audit_key(), message, hashlib.sha256).hexdigest()


def append_audit(conn, event: AuditEvent) -> None:
    """Insert the event in the caller's transaction; never commit here."""
    conn.execute(
        "SELECT pg_advisory_xact_lock(hashtext(%s))",
        (f"audit_chain:{event.workspace_id}",),
    )
    last = conn.execute(
        "SELECT event_hash FROM public.audit_events "
        "WHERE workspace_id=%s AND event_hash<>'' "
        "ORDER BY chain_seq DESC LIMIT 1",
        (event.workspace_id,),
    ).fetchone()
    prev_hash = str(last["event_hash"]) if last else GENESIS
    digest = event_hash(event, prev_hash)
    conn.execute(
        """INSERT INTO public.audit_events
           (event_id,workspace_id,aggregate_type,aggregate_id,action,result,actor_id,
            before_json,after_json,reason,evidence_root_id,batch_op_id,task_id,metadata,created_at,
            prev_hash,event_hash,run_id,plugin_id,correlation_id,
            event_version,actor_type,auth_method,object_digest,code_digest,patch_hash,
            parameter_digest,environment_digest,evidence_refs,gate_id,rule_id,gate_status,
            approval_id,approval_scope,approval_expires,checkpoint_id,parent_event_id,policy_version)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,
                   %s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            event.event_id, event.workspace_id, event.aggregate_type, event.aggregate_id,
            event.action, event.result, event.actor_id,
            json.dumps(event.before, ensure_ascii=False), json.dumps(event.after, ensure_ascii=False),
            event.reason, event.evidence_root_id,
            event.batch_op_id or None, event.task_id or None,
            json.dumps(event.metadata, ensure_ascii=False), event.created_at,
            prev_hash, digest,
            event.run_id, event.plugin_id, event.correlation_id,
            event.event_version, event.actor_type, event.auth_method,
            event.object_digest, event.code_digest, event.patch_hash,
            event.parameter_digest, event.environment_digest,
            json.dumps(list(event.evidence_refs), ensure_ascii=False),
            event.gate_id, event.rule_id, event.gate_status,
            event.approval_id, event.approval_scope,
            event.approval_expires or None, event.checkpoint_id,
            event.parent_event_id, event.policy_version,
        ),
    )
