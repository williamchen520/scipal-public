"""Audit events for code proposals and the bio_code_author worker."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from services.db.pg_pool import core_connection
from services.governance.audit import append_audit, new_event


def _proposal_digest(proposal: dict[str, Any]) -> str:
    files = proposal.get("files") or []
    payload = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def record_code_proposal_created(
    *,
    workspace_id: str,
    actor: str,
    proposal: dict[str, Any],
    task_id: str = "",
    run_id: str = "",
    source: str = "route",
) -> str:
    if not str(workspace_id or "").strip():
        return ""
    proposal_id = str(proposal.get("proposal_id") or "")
    if not proposal_id:
        return ""
    with core_connection() as pg:
        event = new_event(
            workspace_id=workspace_id,
            aggregate_type="code_proposal",
            aggregate_id=proposal_id,
            action="code.proposal.created",
            result="succeeded",
            actor_id=actor,
            task_id=task_id,
            run_id=run_id,
            object_digest=_proposal_digest(proposal),
            parameter_digest=str(proposal.get("parameter_digest") or ""),
            metadata={
                "source": source,
                "provider": str(proposal.get("provider") or ""),
                "model": str(proposal.get("model") or ""),
                "files_count": len(proposal.get("files") or []),
                "citations_count": len(proposal.get("citations") or []),
                "critical_parameter_digest": str(proposal.get("critical_parameter_digest") or ""),
                "runtime_parameter_digest": str(proposal.get("runtime_parameter_digest") or ""),
            },
        )
        append_audit(pg, event)
        pg.commit()
    return event.event_id


def record_bio_code_author_completed(
    *,
    workspace_id: str,
    actor: str,
    task_id: str,
    proposal: dict[str, Any],
    derivation: dict[str, Any] | None,
    run_id: str = "",
) -> str:
    if not str(workspace_id or "").strip() or not str(task_id or "").strip():
        return ""
    derivation = derivation or {}
    with core_connection() as pg:
        event = new_event(
            workspace_id=workspace_id,
            aggregate_type="task",
            aggregate_id=task_id,
            action="bio_code_author.completed",
            result="succeeded",
            actor_id=actor,
            task_id=task_id,
            run_id=run_id,
            object_digest=str(derivation.get("patch_hash") or ""),
            parameter_digest=str(proposal.get("parameter_digest") or ""),
            metadata={
                "proposal_id": str(proposal.get("proposal_id") or ""),
                "provider": str(proposal.get("provider") or ""),
                "model": str(proposal.get("model") or ""),
                "derivation_id": str(derivation.get("derivation_id") or ""),
                "derivation_status": str(derivation.get("status") or ""),
                "test_status": str(derivation.get("test_status") or ""),
            },
        )
        append_audit(pg, event)
        pg.commit()
    return event.event_id
