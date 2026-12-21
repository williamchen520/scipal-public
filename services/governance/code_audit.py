"""Audit events for code proposals and the bio_code_author worker."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from services.db.pg_pool import core_connection
from services.governance.audit import append_audit, new_event
from services.governance.personal_approval import actor_is_human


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


def record_code_proposal_gate(
    *, workspace_id: str, actor: str, proposal: dict[str, Any],
    gate: dict[str, Any], task_id: str = "", run_id: str = "",
) -> str:
    if not str(workspace_id or "").strip():
        return ""
    proposal_id = str(proposal.get("proposal_id") or "")
    if not proposal_id:
        return ""
    bio_rules = gate.get("bio_rules") or {}
    compatibility = gate.get("compatibility") or {}
    with core_connection() as pg:
        event = new_event(
            workspace_id=workspace_id,
            aggregate_type="code_proposal",
            aggregate_id=proposal_id,
            action="code.proposal_gate.evaluated",
            result="succeeded" if gate.get("status") == "passed" else "failed",
            actor_id=actor,
            task_id=task_id,
            run_id=run_id,
            object_digest=str(proposal.get("code_digest") or _proposal_digest(proposal)),
            parameter_digest=str(proposal.get("parameter_digest") or ""),
            gate_status=str(gate.get("status") or ""),
            evidence_refs=tuple(str(item) for item in (proposal.get("citations") or [])),
            metadata={
                "provider": str(proposal.get("provider") or ""),
                "model": str(proposal.get("model") or ""),
                "snapshot": str(proposal.get("base_snapshot") or ""),
                "promotion_ready": bool(gate.get("promotion_ready")),
                "blocking": list(gate.get("blocking") or []),
                "warnings": list(gate.get("warnings") or []),
                "pending": list(gate.get("pending") or []),
                "bio_rules_status": str(bio_rules.get("status") or ""),
                "compatibility_verdict": str(compatibility.get("verdict") or ""),
                "tests_passed": bool((gate.get("tests") or {}).get("passed")),
                "tests_attested": bool((gate.get("tests") or {}).get("attested")),
                "golden_passed": bool((gate.get("golden") or {}).get("passed")),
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


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _record_intelligence_event(
    *, workspace_id: str, actor: str, action: str, aggregate_type: str,
    aggregate_id: str, object_digest: str, metadata: dict[str, Any],
    result: str = "succeeded", evidence_refs: list[str] | tuple[str, ...] = (),
    gate_status: str = "", reason: str = "", task_id: str = "", run_id: str = "",
) -> str:
    if not str(workspace_id or "").strip() or not str(actor or "").strip():
        return ""
    with core_connection() as pg:
        event = new_event(
            workspace_id=workspace_id, aggregate_type=aggregate_type,
            aggregate_id=aggregate_id, action=action, result=result,
            actor_id=actor, task_id=task_id, run_id=run_id,
            object_digest=object_digest,
            evidence_refs=tuple(str(item) for item in evidence_refs),
            gate_status=gate_status, reason=reason, metadata=metadata,
        )
        append_audit(pg, event)
        pg.commit()
    return event.event_id


def record_code_analysis(
    *, workspace_id: str, actor: str, profile: dict[str, Any],
    evidence_refs: list[str] | tuple[str, ...] = (), tool: str = "package_profile",
    task_id: str = "", run_id: str = "",
) -> str:
    package = str(profile.get("package_name") or "")
    version = str(profile.get("version") or "")
    digest = str(profile.get("profile_digest") or _digest(profile))
    return _record_intelligence_event(
        workspace_id=workspace_id, actor=actor,
        action="code.analysis.completed", aggregate_type="code_analysis",
        aggregate_id=f"{package}@{version}", object_digest=digest,
        metadata={
            "package_name": package, "version": version,
            "snapshot_id": str(profile.get("snapshot_id") or ""),
            "commit": str(profile.get("commit") or ""),
            "language": str(profile.get("language") or ""),
            "tool": tool, "evidence_count": len(evidence_refs),
        },
        evidence_refs=evidence_refs, task_id=task_id, run_id=run_id,
    )


def record_code_graph_query(
    *, workspace_id: str, actor: str, package: str, version: str,
    snapshot_id: str, tool: str, query: str, result_count: int,
    evidence_refs: list[str] | tuple[str, ...] = (),
    task_id: str = "", run_id: str = "",
) -> str:
    return _record_intelligence_event(
        workspace_id=workspace_id, actor=actor,
        action="code.graph.queried", aggregate_type="code_graph",
        aggregate_id=f"{package}@{version}",
        object_digest=_digest({"tool": tool, "query": query, "result_count": result_count}),
        metadata={
            "tool": tool, "query": query, "result_count": int(result_count),
            "snapshot_id": snapshot_id,
        },
        evidence_refs=evidence_refs, task_id=task_id, run_id=run_id,
    )


def record_refactor_plan(
    *, workspace_id: str, actor: str, plan: dict[str, Any],
    evidence_refs: list[str] | tuple[str, ...] = (),
    task_id: str = "", run_id: str = "",
) -> str:
    digest = _digest(plan)
    return _record_intelligence_event(
        workspace_id=workspace_id, actor=actor,
        action="code.refactor.plan.created", aggregate_type="code_refactor_plan",
        aggregate_id=f"plan:{digest[:16]}", object_digest=digest,
        metadata={
            "operation": str(plan.get("operation") or ""),
            "source": str(plan.get("source") or ""),
            "target": str(plan.get("target") or ""),
            "status": str(plan.get("status") or ""),
            "affected_files": list(plan.get("affected_files") or []),
            "tests": list(plan.get("tests") or []),
            "rule_gate": list((plan.get("rule_gate") or {}).get("blocking") or []),
            "requires_approval": bool(plan.get("requires_approval")),
        },
        evidence_refs=evidence_refs, task_id=task_id, run_id=run_id,
    )


def record_compatibility_gate(
    *, workspace_id: str, actor: str, result: dict[str, Any],
    evidence_refs: list[str] | tuple[str, ...] = (),
    task_id: str = "", run_id: str = "",
) -> str:
    before = result.get("before") or {}
    after = result.get("after") or {}
    digest = _digest(result)
    return _record_intelligence_event(
        workspace_id=workspace_id, actor=actor,
        action="code.compatibility.evaluated", aggregate_type="code_compatibility",
        aggregate_id=(
            f"{before.get('package_name')}@{before.get('version')}"
            f"->{after.get('package_name')}@{after.get('version')}"
        ),
        object_digest=digest,
        metadata={
            "verdict": str(result.get("verdict") or ""),
            "promotable": bool(result.get("promotable")),
            "reasons": list(result.get("reasons") or []),
            "api_diff": dict(result.get("api_diff") or {}),
            "tests": dict(result.get("tests") or {}),
            "golden": dict(result.get("golden") or {}),
            "plan": result.get("plan"),
        },
        result="succeeded" if result.get("promotable") else "failed",
        gate_status=str(result.get("verdict") or ""),
        evidence_refs=evidence_refs, task_id=task_id, run_id=run_id,
    )


def record_code_review_decision(
    *, workspace_id: str, actor: str, decision: dict[str, Any],
    plan: dict[str, Any] | None = None,
    evidence_refs: list[str] | tuple[str, ...] = (),
    task_id: str = "", run_id: str = "",
) -> str:
    decision_value = str(decision.get("decision") or "").strip()
    if decision_value not in {"approved", "rejected"}:
        return ""
    if not actor_is_human(actor):
        return ""
    digest = _digest(decision)
    plan_digest = _digest(plan) if plan else ""
    return _record_intelligence_event(
        workspace_id=workspace_id, actor=actor,
        action="code.review.decided", aggregate_type="code_review",
        aggregate_id=plan_digest[:24] if plan_digest else digest[:24],
        object_digest=digest, result=decision_value,
        reason=str(decision.get("reason") or ""),
        metadata={
            "decision": decision_value,
            "reason": str(decision.get("reason") or ""),
            "plan_digest": plan_digest,
            "package_name": str(decision.get("package_name") or ""),
            "version": str(decision.get("version") or ""),
            "snapshot_id": str(decision.get("snapshot_id") or ""),
            "commit": str(decision.get("commit") or ""),
            "bundle_digest": str(decision.get("bundle_digest") or ""),
            "persisted_to_audit_chain": True,
        },
        evidence_refs=evidence_refs, task_id=task_id, run_id=run_id,
    )


def record_archify_check(
    *, workspace_id: str, actor: str, result: dict[str, Any],
    task_id: str = "", run_id: str = "",
) -> str:
    commit = str(result.get("archify_commit") or "")
    exit_code = int(result.get("exit_code") or 0)
    summary = dict(result.get("summary") or {})
    return _record_intelligence_event(
        workspace_id=workspace_id, actor=actor,
        action="code.architecture.checked",
        aggregate_type="code_architecture",
        aggregate_id=f"archify:{commit[:12]}" if commit else "archify",
        object_digest=_digest(result),
        result="succeeded" if "findings" in result else "failed",
        gate_status="passed" if exit_code == 0 else "failed",
        metadata={
            "archify_commit": commit,
            "pinned": bool(result.get("pinned")),
            "boundary_findings": int(result.get("boundary_findings") or 0),
            "scipal_violations": result.get("scipal_violations"),
            "parity_ok": result.get("parity_ok"),
            "findings": int(result.get("findings") or 0),
            "summary": summary,
            "analysis": dict(result.get("analysis") or {}),
            "rules": list(result.get("rules") or []),
            "policy_path": str(result.get("policy_path") or ""),
            "policy_sha256": str(result.get("policy_sha256") or ""),
            "baseline": str(result.get("baseline") or ""),
            "exit_code": exit_code,
        },
        evidence_refs=[str(item) for item in result.get("boundary_ids") or []],
        task_id=task_id, run_id=run_id,
    )
