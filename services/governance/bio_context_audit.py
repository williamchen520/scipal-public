"""Audit binding for BioContextPack consumption."""
from __future__ import annotations

from typing import Any

from services.db.pg_pool import core_connection
from services.governance.audit import append_audit, new_event
from services.runtime.bio_context import ContextPackError, validate_context_pack


def record_bio_context_used(
    *,
    workspace_id: str,
    actor: str,
    pack: dict[str, Any],
    task_id: str = "",
    run_id: str = "",
    result: str = "succeeded",
    consumer: str = "",
) -> str:
    """Record which bounded context pack a consumer used.

    The event carries the pack digest as object_digest and as metadata, plus
    evidence refs and trace keys. It does not copy the full pack payload.
    """
    if not str(workspace_id or "").strip() or not str(actor or "").strip():
        return ""
    if not isinstance(pack, dict):
        raise ContextPackError("context pack must be an object")
    errors = validate_context_pack(pack)
    if errors:
        raise ContextPackError("; ".join(errors))
    context_id = str(pack["context_id"])
    digest = str(pack["context_digest"])
    metadata = {
        "context_id": context_id,
        "context_digest": digest,
        "case_id": str(pack.get("case_id") or ""),
        "stage": str(pack.get("stage") or ""),
        "policy_version": str(pack.get("policy_version") or ""),
        "data_class": str(pack.get("data_class") or ""),
        "consumer": str(consumer or pack.get("consumer") or ""),
        "token_budget": int(pack.get("token_budget") or 0),
        "tokens_used": int(pack.get("tokens_used") or 0),
        "node_count": len(pack.get("nodes") or []),
        "edge_count": len(pack.get("edges") or []),
        "evidence_ref_count": len(pack.get("evidence_refs") or []),
    }
    with core_connection() as pg:
        event = new_event(
            workspace_id=workspace_id,
            aggregate_type="bio_context",
            aggregate_id=context_id,
            action="bio.context.used",
            result=result,
            actor_id=actor,
            task_id=task_id or str(pack.get("task_id") or ""),
            run_id=run_id or str(pack.get("run_id") or ""),
            object_digest=digest,
            policy_version=str(pack.get("policy_version") or ""),
            evidence_refs=tuple(str(item) for item in (pack.get("evidence_refs") or [])),
            metadata=metadata,
        )
        append_audit(pg, event)
        pg.commit()
    return event.event_id
