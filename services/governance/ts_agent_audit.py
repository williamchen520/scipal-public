"""Audit records for TS Agent gateway calls and grants."""
from __future__ import annotations

from typing import Any

from services.db.pg_pool import core_connection
from services.governance.audit import append_audit, new_event
from services.runtime.bio_context import ContextPackError
from services.runtime.canonical_json import sha256_hex
from services.runtime.ts_agent_context import validate_context_anchor


def record_ts_agent_tool_call(
    *,
    workspace_id: str,
    actor: str,
    provider: str,
    tool_id: str,
    stage: str,
    result: str,
    task_id: str = "",
    run_id: str = "",
    session_id: str = "",
    context_digest: str = "",
    arguments: dict[str, Any] | None = None,
    approval_id: str = "",
    reason: str = "",
) -> str:
    """Record a gateway tool call without copying full arguments by default."""
    if not str(workspace_id or "").strip() or not str(actor or "").strip():
        return ""
    arguments_digest = (
        "sha256:" + sha256_hex(arguments) if isinstance(arguments, dict) else ""
    )
    with core_connection() as pg:
        event = new_event(
            workspace_id=workspace_id,
            aggregate_type="ts_agent_tool",
            aggregate_id=f"{task_id or 'task'}:{tool_id}",
            action="ts_agent.tool.called",
            result=result,
            actor_id=actor,
            task_id=task_id,
            run_id=run_id,
            object_digest=arguments_digest,
            approval_id=approval_id,
            reason=reason,
            metadata={
                "provider": str(provider or ""),
                "session_id": str(session_id or ""),
                "tool_id": str(tool_id or ""),
                "stage": str(stage or ""),
                "context_digest": str(context_digest or ""),
                "arguments_digest": arguments_digest,
            },
        )
        append_audit(pg, event)
        pg.commit()
    return event.event_id


def record_ts_agent_session_bound(
    *,
    workspace_id: str,
    actor: str,
    provider: str,
    session_id: str,
    context_id: str,
    context_digest: str,
    agent_version: str = "",
    task_id: str = "",
    run_id: str = "",
    result: str = "succeeded",
) -> str:
    """Bind a provider session to one SciPal context and task/run."""
    if not all(str(value or "").strip() for value in (
        workspace_id, actor, session_id, context_id, context_digest,
    )):
        return ""
    with core_connection() as pg:
        event = new_event(
            workspace_id=workspace_id,
            aggregate_type="ts_agent_session",
            aggregate_id=str(session_id),
            action="ts_agent.session.bound",
            result=result,
            actor_id=actor,
            task_id=task_id,
            run_id=run_id,
            object_digest=str(context_digest),
            metadata={
                "provider": str(provider or ""),
                "agent_version": str(agent_version or ""),
                "session_id": str(session_id),
                "context_id": str(context_id),
                "context_digest": str(context_digest),
            },
        )
        append_audit(pg, event)
        pg.commit()
    return event.event_id


def record_ts_agent_compaction(
    *,
    workspace_id: str,
    actor: str,
    anchor: dict[str, Any],
    provider: str = "ts_agent",
    agent_version: str = "",
    session_id: str = "",
    before_tokens: int = 0,
    after_tokens: int = 0,
    summary_hash: str = "",
    kept_entries: int = 0,
    evidence_refs_present: bool = True,
    approval_state_preserved: bool = True,
    result: str = "succeeded",
    failure_reason: str = "",
) -> str:
    if not str(workspace_id or "").strip() or not str(actor or "").strip():
        return ""
    errors = validate_context_anchor(anchor)
    if errors:
        raise ContextPackError("; ".join(errors))
    if not str(session_id or "").strip() or not str(summary_hash or "").strip():
        raise ContextPackError("compaction requires session_id and summary_hash")
    with core_connection() as pg:
        event = new_event(
            workspace_id=workspace_id,
            aggregate_type="ts_agent_context",
            aggregate_id=str(anchor.get("context_id") or ""),
            action="provider.context.compacted",
            result=result,
            actor_id=actor,
            task_id=str(anchor.get("task_id") or ""),
            run_id=str(anchor.get("run_id") or ""),
            object_digest=str(summary_hash),
            evidence_refs=tuple(str(item) for item in anchor.get("evidence_refs") or []),
            metadata={
                "provider": str(provider or ""),
                "agent_version": str(agent_version or ""),
                "session_id": str(session_id or ""),
                "context_id": str(anchor.get("context_id") or ""),
                "context_digest": str(anchor.get("context_digest") or ""),
                "anchor_digest": str(anchor.get("anchor_digest") or ""),
                "before_tokens": int(before_tokens),
                "after_tokens": int(after_tokens),
                "summary_hash": str(summary_hash),
                "kept_entries": int(kept_entries),
                "evidence_refs_present": bool(evidence_refs_present),
                "approval_state_preserved": bool(approval_state_preserved),
                "failure_reason": str(failure_reason or ""),
            },
        )
        append_audit(pg, event)
        pg.commit()
    return event.event_id
