"""Audit records for TS Agent gateway calls and grants."""
from __future__ import annotations

from typing import Any

from services.db.pg_pool import core_connection
from services.governance.audit import append_audit, new_event
from services.runtime.canonical_json import sha256_hex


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
