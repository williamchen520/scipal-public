"""S9 Phase 3 single worker: paper metadata and controlled code_rag sandbox."""
from __future__ import annotations

from services.observability.logging_setup import get_logger

logger = get_logger(__name__)

import json
import os
import socket
import threading
from pathlib import Path
import time
import uuid
from dataclasses import asdict, replace
from datetime import datetime, timezone
from typing import Any

from services.db.pg_pool import pg_connection

from services.db.pg_pool import core_connection
from services.evidence.anchors import corpus_dsn
from services.agents.builtin import build_agent_registry
from services.agents.bio_code import (
    CodeAuthoringError,
    CodeAuthoringRequest,
    build_code_authoring_provider,
)
from services.agents.contracts import AgentResult
from services.governance.audit import append_audit
from services.governance.code_audit import (
    record_bio_code_author_completed,
    record_code_proposal_gate,
    record_code_proposal_created,
)
from services.governance.code_proposal_gate import evaluate_code_proposal
from services.hypothesis.candidates import collect as collect_hypothesis_candidates
from services.plugins import PluginRegistry, PluginRunner
from services.runtime.orchestrator import Orchestrator, PluginInvocation
from services.runtime.agent_loop import BoundedAgentLoop
from services.runtime.async_inbox import DurableAsyncResultInbox
from services.runtime.code_workspaces import CodeWorkspaceRegistry
from services.review.llm_client import create_llm_client
from services.scheduler.sandbox import run_code_rag
from services.scheduler.hitl import request_human
from services.scheduler.retry import classify_task_error, failure_error_code, should_retry
from services.scheduler.project_quota import PROJECT_QUOTA_CLAIM_LOCK_KEY
from services.scheduler.task_trace import trace_event

MAX_ATTEMPTS = 3
LEASE_SECONDS = 60
HEARTBEAT_SECONDS = 20


def _trace(task: dict[str, Any], event: str, **fields: Any) -> None:
    try:
        trace_event(
            str(task.get("task_id") or ""),
            event,
            run_id=str(task.get("run_id") or ""),
            worker=str(fields.pop("worker", "")),
            **fields,
        )
    except Exception:  # noqa: BLE001
        pass


def backoff_seconds(attempts: int) -> int:
    return {1: 5, 2: 30}.get(attempts, 120)


def validate_paper_input(payload: dict[str, Any]) -> str:
    paper_id = str(payload.get("paper_id") or "").strip()
    if not paper_id:
        raise ValueError("paper_id required")
    return paper_id


def execute_paper_analysis(payload: dict[str, Any]) -> dict[str, Any]:
    paper_id = validate_paper_input(payload)
    dsn = corpus_dsn()
    if dsn:
        with pg_connection(dsn) as pg:
            row = pg.execute(
                "SELECT paper_id,title,doi,year,journal,authors FROM papers WHERE paper_id=%s",
                (paper_id,),
            ).fetchone()
    else:
        with core_connection() as pg:
            row = pg.execute(
                "SELECT paper_id,title,doi,year,journal,authors FROM papers WHERE paper_id=%s",
                (paper_id,),
            ).fetchone()
    if not row:
        raise ValueError(f"paper not found: {paper_id}")
    data = dict(row)
    return {
        "kind": "paper_analysis",
        "analysis_mode": "metadata_only",
        "paper": data,
        "note": "Phase 2 returns paper metadata; semantic paper analysis is later.",
    }


def validate_hypothesis_collect_input(payload: dict[str, Any]) -> dict[str, Any]:
    hypothesis_id = str(payload.get("hypothesis_id") or "").strip()
    query = str(payload.get("query") or "").strip()
    if not hypothesis_id:
        raise ValueError("hypothesis_id required")
    if not query:
        raise ValueError("query required")
    return {
        "hypothesis_id": hypothesis_id,
        "query": query,
        "mechanism_id": str(payload.get("mechanism_id") or "").strip(),
        "limit": max(1, min(int(payload.get("limit") or 8), 20)),
    }


def execute_hypothesis_collect(payload: dict[str, Any]) -> dict[str, Any]:
    args = validate_hypothesis_collect_input(payload)
    result = collect_hypothesis_candidates(
        args["hypothesis_id"],
        args["query"],
        mechanism_id=args["mechanism_id"],
        limit=args["limit"],
    )
    return {"kind": "hypothesis_collect", **result}


def _plugin_audit_sink(event: Any) -> None:
    event = replace(
        event,
        workspace_id=os.environ.get("SCIPAL_DEFAULT_WORKSPACE_ID", "ws_default"),
    )
    with core_connection() as pg:
        append_audit(pg, event)
        pg.commit()


def execute_plugin_run(
    payload: dict[str, Any],
    *,
    task_id: str,
    run_id: str = "",
) -> dict[str, Any]:
    plugin_id = str(payload.get("plugin_id") or "").strip()
    plugin_input = payload.get("input") or {}
    if not plugin_id:
        raise ValueError("plugin_id required")
    if not isinstance(plugin_input, dict):
        raise ValueError("plugin input must be an object")

    registry = PluginRegistry().load()
    runner = PluginRunner(registry, audit_sink=_plugin_audit_sink)
    run = runner.run(
        plugin_id,
        plugin_input,
        task_id=task_id,
        correlation_id=run_id or task_id,
    )
    return {
        "kind": "plugin_run",
        "plugin_id": run.plugin_id,
        "run_id": run.run_id,
        "output": run.output or {},
    }


def _bio_code_search(library_id: str):
    def search(query: str, top_k: int):
        from code_rag.search import search as code_search
        return code_search(query, library_id=library_id, top_k=top_k)
    return search


def _bio_code_architecture_diagnostics(payload: dict[str, Any], base_snapshot: str):
    artifact = str(payload.get("architecture_diagnostics_artifact") or "").strip()
    if not artifact:
        return None
    if not base_snapshot:
        raise ValueError("base_snapshot required with architecture_diagnostics_artifact")
    path = Path(artifact)
    if not path.is_file():
        raise ValueError("architecture diagnostics artifact not found")
    commit = str(payload.get("base_commit") or "").strip()
    from code_rag.architecture_diagnostics import SnapshotArtifactDiagnosticsProvider
    provider = SnapshotArtifactDiagnosticsProvider(
        path, snapshot_id=base_snapshot, commit=commit,
    )

    def diagnostics():
        return provider.architecture_diagnostics(
            snapshot_id=base_snapshot, commit=commit,
            scope="package", top_k=5,
        )

    return diagnostics


def _bio_code_proposal_gate_inputs(
    payload: dict[str, Any], base_snapshot: str, base_commit: str,
    proposal: Any = None, workspace_id: str = "", actor: str = "",
) -> dict[str, Any]:
    raw = payload.get("proposal_gate")
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("proposal_gate must be an object")
    from code_rag.compatibility_gate import evaluate_compatibility
    from code_rag.package_profile import build_package_profile

    inputs: dict[str, Any] = {}
    tests = raw.get("tests")
    golden = raw.get("golden")
    if tests is not None:
        inputs["tests"] = tests
    if golden is not None:
        inputs["golden"] = golden
    sandbox = raw.get("sandbox")
    if sandbox is not None:
        if tests is not None:
            raise ValueError("proposal_gate.tests and sandbox are mutually exclusive")
        if not isinstance(sandbox, dict):
            raise ValueError("proposal_gate.sandbox must be an object")
        if proposal is None:
            raise ValueError("proposal required for proposal_gate.sandbox")
        if not workspace_id:
            raise ValueError("workspace_id required for proposal_gate.sandbox")
        approval_id = str(sandbox.get("approval_id") or "").strip()
        if not approval_id:
            raise ValueError("proposal_gate.sandbox.approval_id required")
        proposal_dict = proposal if isinstance(proposal, dict) else asdict(proposal)
        from services.governance.approvals import ApprovalRegistry
        ApprovalRegistry().use(
            approval_id, workspace_id=workspace_id,
            action="code.proposal.sandbox_execute",
            target_type="code_proposal",
            target_id=str(proposal_dict.get("proposal_id") or ""),
            target_digest=str(proposal_dict.get("code_digest") or ""),
            actor=actor,
        )
        from services.runtime.sandbox_client import execute_proposal
        tests = execute_proposal(
            proposal_dict,
            test_module=str(sandbox.get("test_module") or ""),
            language=str(sandbox.get("language") or "python"),
            image=str(sandbox.get("image") or "scipal-app:latest"),
            timeout=int(sandbox.get("timeout") or 60),
        )
        inputs["tests"] = tests
    package_root = str(raw.get("package_root") or "").strip()
    candidate_root = str(raw.get("candidate_root") or "").strip()
    compatibility = raw.get("compatibility")
    if candidate_root and not package_root:
        raise ValueError("proposal_gate.package_root required with candidate_root")
    if package_root:
        base = Path(package_root)
        if not base.is_dir():
            raise ValueError("proposal_gate.package_root not found")
        base_profile = build_package_profile(
            base, snapshot_id=base_snapshot, commit=base_commit,
        )
        profile = base_profile
        if candidate_root:
            candidate = Path(candidate_root)
            if not candidate.is_dir():
                raise ValueError("proposal_gate.candidate_root not found")
            profile = build_package_profile(
                candidate, snapshot_id=base_snapshot, commit=base_commit,
            )
        inputs["profile"] = profile
        if compatibility is not None:
            if not isinstance(compatibility, dict):
                raise ValueError("proposal_gate.compatibility must be an object")
            inputs["compatibility"] = compatibility
        elif candidate_root:
            inputs["compatibility"] = evaluate_compatibility(
                base_profile, profile, tests=tests, golden=golden,
            )
    elif compatibility is not None:
        if not isinstance(compatibility, dict):
            raise ValueError("proposal_gate.compatibility must be an object")
        inputs["compatibility"] = compatibility
    return inputs


def execute_bio_code_author(
    payload: dict[str, Any],
    *,
    task_id: str,
    run_id: str = "",
) -> dict[str, Any]:
    """BioAgent code-authoring worker branch.

    Defaults to SciPal CodeRAG + SciPal model; DSH is only used when the
    deployment explicitly selects it via SCIPAL_BIO_CODE_PROVIDER.
    """
    task = str(payload.get("task") or "").strip()
    library_id = str(payload.get("library_id") or "").strip()
    if not task:
        raise ValueError("task required")
    if not library_id:
        raise ValueError("library_id required")
    raw_paths = payload.get("target_paths") or ()
    if isinstance(raw_paths, str):
        raw_paths = [raw_paths]
    if not isinstance(raw_paths, (list, tuple)):
        raise ValueError("target_paths must be a list")
    top_k = max(1, min(int(payload.get("top_k") or 5), 10))
    client = create_llm_client()
    base_snapshot = str(payload.get("base_snapshot") or "")
    base_commit = str(payload.get("base_commit") or "")
    workspace_id = str(payload.get("workspace_id") or "").strip()
    actor = str(payload.get("actor") or "bio_code_author_worker").strip()
    provider = build_code_authoring_provider(
        _bio_code_search(library_id),
        client.chat,
        model=str(getattr(client, "model", "") or ""),
        architecture_diagnostics=_bio_code_architecture_diagnostics(
            payload, base_snapshot,
        ),
    )
    proposal = provider.propose(CodeAuthoringRequest(
        task=task,
        target_paths=tuple(str(path) for path in raw_paths),
        base_snapshot=base_snapshot,
        top_k=top_k,
    ))
    gate_inputs = _bio_code_proposal_gate_inputs(
        payload, base_snapshot, base_commit,
        proposal=proposal, workspace_id=workspace_id, actor=actor,
    )
    gate = evaluate_code_proposal(
        proposal, target_paths=raw_paths, expected_snapshot=base_snapshot,
        **gate_inputs,
    )
    if workspace_id:
        record_code_proposal_gate(
            workspace_id=workspace_id, actor=actor,
            proposal=asdict(proposal), gate=gate,
            task_id=task_id, run_id=run_id,
        )
    if gate["status"] == "failed":
        raise CodeAuthoringError(
            "code proposal gate failed: " + "; ".join(gate["blocking"]),
            "proposal_gate_failed",
        )
    proposal = replace(proposal, proposal_gate=gate)
    proposal_dict = asdict(proposal)
    derivation = None
    code_workspace_id = str(payload.get("code_workspace_id") or "").strip()
    if code_workspace_id:
        if not workspace_id:
            raise ValueError("workspace_id required when code_workspace_id is provided")
        derivation = CodeWorkspaceRegistry().create_candidate_from_proposal(
            workspace_id,
            actor,
            code_workspace_id,
            proposal_dict,
            notes=str(payload.get("notes") or ""),
        )
        tested = gate_inputs.get("tests")
        if (
            derivation and isinstance(tested, dict)
            and bool((gate.get("tests") or {}).get("attested"))
        ):
            recorded = CodeWorkspaceRegistry().record_test_attestation(
                workspace_id,
                str(derivation.get("derivation_id") or ""),
                tested,
            )
            derivation = recorded or derivation
    if workspace_id:
        record_code_proposal_created(
            workspace_id=workspace_id,
            actor=actor,
            proposal=proposal_dict,
            task_id=task_id,
            run_id=run_id,
            source="bio_code_author_worker",
        )
        record_bio_code_author_completed(
            workspace_id=workspace_id,
            actor=actor,
            task_id=task_id,
            proposal=proposal_dict,
            derivation=derivation,
            run_id=run_id,
        )
    return {
        "kind": "bio_code_author",
        "proposal": proposal_dict,
        "proposal_gate": gate,
        "derivation": derivation,
    }


def _plugin_invocations(payload: dict[str, Any]) -> list[PluginInvocation]:
    nodes = payload.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("nodes must be a non-empty list")
    invocations: list[PluginInvocation] = []
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            raise ValueError(f"node {index} must be an object")
        invocation_id = str(node.get("invocation_id") or node.get("id") or "").strip()
        if not invocation_id:
            raise ValueError(f"node {index} requires invocation_id")
        capability = str(node.get("capability") or "").strip()
        plugin_id = str(node.get("plugin_id") or "").strip()
        if not capability and not plugin_id:
            raise ValueError(f"node {invocation_id} requires capability or plugin_id")
        node_payload = node.get("payload", node.get("input", {}))
        if not isinstance(node_payload, dict):
            raise ValueError(f"node {invocation_id} payload must be an object")
        depends_on = node.get("depends_on") or []
        if isinstance(depends_on, str):
            depends_on = [depends_on]
        if not isinstance(depends_on, (list, tuple)):
            raise ValueError(f"node {invocation_id} depends_on must be a list")
        evidence_refs = node.get("evidence_refs") or []
        if isinstance(evidence_refs, str):
            evidence_refs = [evidence_refs]
        if not isinstance(evidence_refs, (list, tuple)):
            raise ValueError(f"node {invocation_id} evidence_refs must be a list")
        invocations.append(
            PluginInvocation(
                invocation_id=invocation_id,
                capability=capability,
                payload=dict(node_payload),
                depends_on=tuple(str(dep) for dep in depends_on),
                timeout_seconds=float(node.get("timeout_seconds") or 30.0),
                plugin_id=plugin_id,
                evidence_refs=tuple(str(ref) for ref in evidence_refs),
                human_gate=str(node.get("human_gate") or ""),
            )
        )
    return invocations


def execute_plugin_dag(
    payload: dict[str, Any],
    *,
    task_id: str,
    run_id: str = "",
) -> dict[str, Any]:
    invocations = _plugin_invocations(payload)
    registry = PluginRegistry().load()
    runner = PluginRunner(registry, audit_sink=_plugin_audit_sink)
    orchestrator = Orchestrator(registry, runner, audit_sink=_plugin_audit_sink)
    result = orchestrator.run_dag(
        invocations,
        task_id=task_id,
        correlation_id=run_id or task_id,
    )
    return {
        "kind": "plugin_dag",
        "ok": bool(result["ok"]),
        "order": list(result["order"]),
        "correlation_id": result["correlation_id"],
        "results": [asdict(item) for item in result["results"]],
    }


def execute_agent_loop(
    payload: dict[str, Any],
    *,
    task_id: str,
    run_id: str = "",
) -> dict[str, Any]:
    agent_id = str(payload.get("agent_id") or "reference_clustering").strip()
    task_payload = payload.get("task", payload.get("input", {}))
    if not isinstance(task_payload, dict):
        raise ValueError("agent task must be an object")
    max_attempts = max(1, min(int(payload.get("max_attempts") or 3), 10))
    delegate_id = str(payload.get("delegate_agent_id") or "").strip()
    registry = build_agent_registry()
    agent = registry.get(agent_id)
    if agent is None:
        raise ValueError(f"unknown agent: {agent_id}")
    delegate = registry.get(delegate_id) if delegate_id else None
    if delegate_id and delegate is None:
        raise ValueError(f"unknown delegate agent: {delegate_id}")
    task = dict(task_payload)
    task.setdefault("run_id", run_id or task_id)
    result = BoundedAgentLoop(max_attempts=max_attempts).run(
        agent,
        task,
        task_id=task_id,
        delegate_agent=delegate,
        delegate_agent_id=delegate_id,
    )
    if result.status not in {"succeeded", "delegated"}:
        raise RuntimeError(f"agent loop {result.status}: {result.error}")
    return {"kind": "agent_loop", "status": result.status, "result": asdict(result)}


def execute_agent_async(
    payload: dict[str, Any],
    *,
    task_id: str,
    run_id: str = "",
) -> dict[str, Any]:
    job_id = str(payload.get("job_id") or f"job_{task_id}").strip()
    agent_id = str(payload.get("agent_id") or "reference_clustering").strip()
    inbox = DurableAsyncResultInbox()
    inbox.register(job_id, task_id, agent_id)
    result = inbox.poll(job_id)
    if result is None:
        return {
            "kind": "agent_async",
            "status": "awaiting_result",
            "job_id": job_id,
            "agent_id": agent_id,
        }
    if result.status not in {"succeeded", "delegated"}:
        raise RuntimeError(f"async agent {result.status}: {result.error}")
    return {
        "kind": "agent_async",
        "status": result.status,
        "async_job_id": job_id,
        "result": asdict(result),
    }


def await_external_result(
    task_id: str,
    worker: str,
    async_info: dict[str, Any],
) -> dict[str, Any]:
    with core_connection() as pg:
        row = pg.execute(
            "UPDATE agent_tasks SET status='awaiting_result', lease_until=NULL, "
            "claimed_by=NULL, result_json=coalesce(result_json,'{}'::jsonb) || %s::jsonb, "
            "updated_at=now() WHERE task_id=%s AND claimed_by=%s AND status='running' "
            "RETURNING *",
            (json.dumps({"async_job": async_info}, ensure_ascii=False), task_id, worker),
        ).fetchone()
        pg.commit()
    if not row:
        raise ValueError("task is not running for this worker")
    return dict(row)


def execute_agent_async_result(
    payload: dict[str, Any],
    *,
    task_id: str,
    run_id: str = "",
) -> dict[str, Any]:
    job_id = str(payload.get("job_id") or "").strip()
    if not job_id:
        raise ValueError("job_id required")
    target_task_id = str(payload.get("target_task_id") or "").strip()
    result_payload = payload.get("result")
    error_text = str(payload.get("error") or "")
    result = None
    if result_payload is not None:
        if not isinstance(result_payload, dict):
            raise ValueError("async result must be an object")
        result = AgentResult.from_dict(result_payload)
    if result is None and not error_text:
        raise ValueError("result or error required")
    inbox = DurableAsyncResultInbox()
    job = inbox.get_job(job_id)
    if not job:
        raise ValueError("unknown async job")
    if target_task_id and str(job.get("task_id")) != target_task_id:
        raise ValueError("async job does not belong to target task")
    completed = inbox.complete(job_id, result=result, error=error_text)
    with core_connection() as pg:
        row = pg.execute(
            "SELECT task_id,status FROM agent_tasks WHERE task_id=%s FOR UPDATE",
            (completed.task_id,),
        ).fetchone()
        if row and str(row["status"]) == "awaiting_result":
            pg.execute(
                "UPDATE agent_tasks SET status='queued', lease_until=NULL, "
                "updated_at=now() WHERE task_id=%s",
                (completed.task_id,),
            )
            pg.commit()
    return {
        "kind": "agent_async_result",
        "job_id": job_id,
        "target_task_id": completed.task_id,
        "status": completed.status,
    }


def _heartbeat_loop(task_id: str, worker: str, stop: threading.Event) -> None:
    while not stop.wait(HEARTBEAT_SECONDS):
        with core_connection() as pg:
            pg.execute(
                "UPDATE agent_tasks SET lease_until=now()+interval '60 seconds', updated_at=now() "
                "WHERE task_id=%s AND claimed_by=%s AND status='running'",
                (task_id, worker),
            )
            pg.commit()


def claim(worker: str) -> dict[str, Any] | None:
    with core_connection() as pg:
        pg.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s)::bigint)",
            (PROJECT_QUOTA_CLAIM_LOCK_KEY,),
        )
        row = pg.execute(
            """
            UPDATE agent_tasks
            SET status='running', claimed_by=%s,
                lease_until=now()+interval '60 seconds',
                attempts=attempts+1, updated_at=now()
            WHERE task_id = (
                SELECT t.task_id FROM agent_tasks t
                WHERE t.status='queued'
                  AND (t.lease_until IS NULL OR t.lease_until < now())
                  AND (
                    COALESCE(t.input_json->>'project_id', '') = ''
                    OR NOT EXISTS (
                      SELECT 1 FROM project_quotas q
                      WHERE q.project_id = t.input_json->>'project_id'
                        AND (
                          (
                            q.max_running > 0
                            AND (
                              SELECT count(*) FROM agent_tasks r
                              WHERE r.status='running'
                                AND r.input_json->>'project_id' = q.project_id
                            ) >= q.max_running
                          )
                          OR (
                            (q.task_type_limits ? t.type)
                            AND (q.task_type_limits->>t.type) ~ '^[0-9]+$'
                            AND (q.task_type_limits->>t.type)::int > 0
                            AND (
                              SELECT count(*) FROM agent_tasks r
                              WHERE r.status='running'
                                AND r.input_json->>'project_id' = q.project_id
                                AND r.type = t.type
                            ) >= (q.task_type_limits->>t.type)::int
                          )
                        )
                    )
                  )
                ORDER BY
                  CASE
                    WHEN lower(t.input_json->>'priority') = 'high' THEN 0
                    WHEN lower(t.input_json->>'priority') IN ('normal', 'medium') THEN 5
                    WHEN lower(t.input_json->>'priority') = 'low' THEN 9
                    WHEN (t.input_json->>'priority') ~ '^[0-9]+$'
                    THEN (t.input_json->>'priority')::int
                    ELSE 5
                  END,
                  t.created_at
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING *
            """,
            (worker,),
        ).fetchone()
        pg.commit()
    return dict(row) if row else None


def complete(task_id: str, worker: str, result: dict[str, Any]) -> None:
    with core_connection() as pg:
        pg.execute(
            "UPDATE agent_tasks SET status='completed', result_json=%s::jsonb, "
            "error_code=NULL, error_message=NULL, updated_at=now() "
            "WHERE task_id=%s AND claimed_by=%s AND status='running'",
            (json.dumps(result), task_id, worker),
        )
        pg.commit()


def fail(task_id: str, worker: str, attempts: int, error: Exception, error_class: str = "") -> str:
    error_class = error_class or classify_task_error(error)
    if not should_retry(attempts, error_class, MAX_ATTEMPTS):
        status = "failed"
        error_code = failure_error_code(error_class)
        with core_connection() as pg:
            pg.execute(
                "UPDATE agent_tasks SET status='failed', error_code=%s, "
                "error_message=%s, updated_at=now() "
                "WHERE task_id=%s AND claimed_by=%s AND status='running'",
                (error_code, str(error)[:500], task_id, worker),
            )
            pg.commit()
        return status
    with core_connection() as pg:
        pg.execute(
            "UPDATE agent_tasks SET status='queued', lease_until=now()+make_interval(secs=>%s), "
            "error_code='retry', error_message=%s, updated_at=now() "
            "WHERE task_id=%s AND claimed_by=%s AND status='running'",
            (backoff_seconds(attempts), str(error)[:500], task_id, worker),
        )
        pg.commit()
    return "queued"


def run_once(worker: str) -> dict[str, Any] | None:
    task = claim(worker)
    if not task:
        return None
    task_id = str(task["task_id"])
    attempts = int(task.get("attempts") or 1)
    started = time.perf_counter()
    _trace(task, "claimed", worker=worker, status="running", extra={"attempts": attempts})
    stop = threading.Event()
    thread = threading.Thread(target=_heartbeat_loop, args=(task_id, worker, stop), daemon=True)
    thread.start()
    try:
        task_type = str(task.get("type"))
        payload = dict(task.get("input_json") or {})
        result_meta = task.get("result_json") or {}
        approved = (
            isinstance(result_meta, dict)
            and (result_meta.get("last_human_decision") or {}).get("decision") == "approve"
        )
        if payload.get("requires_human") and not approved:
            request_human(task_id, worker, str(payload.get("human_reason") or "human review required"))
            _trace(task, "waiting_human", worker=worker, status="waiting_human")
            return {"task_id": task_id, "status": "waiting_human"}
        if task_type == "paper_analysis":
            result = execute_paper_analysis(payload)
        elif task_type == "hypothesis_collect":
            result = execute_hypothesis_collect(payload)
        elif task_type == "code_rag":
            artifact_dir = Path("logs") / "agent_artifacts" / task_id
            result = run_code_rag(payload, artifact_dir=artifact_dir)
        elif task_type == "plugin_run":
            result = execute_plugin_run(
                payload,
                task_id=task_id,
                run_id=str(task.get("run_id") or ""),
            )
        elif task_type == "plugin_dag":
            result = execute_plugin_dag(
                payload,
                task_id=task_id,
                run_id=str(task.get("run_id") or ""),
            )
        elif task_type == "agent_loop":
            result = execute_agent_loop(
                payload,
                task_id=task_id,
                run_id=str(task.get("run_id") or ""),
            )
        elif task_type == "bio_code_author":
            result = execute_bio_code_author(
                payload,
                task_id=task_id,
                run_id=str(task.get("run_id") or ""),
            )
        elif task_type == "agent_async":
            result = execute_agent_async(
                payload,
                task_id=task_id,
                run_id=str(task.get("run_id") or ""),
            )
            if result.get("status") == "awaiting_result":
                await_external_result(task_id, worker, result)
                _trace(task, "awaiting_result", worker=worker, status="awaiting_result")
                return {"task_id": task_id, "status": "awaiting_result"}
        elif task_type == "agent_async_result":
            result = execute_agent_async_result(
                payload,
                task_id=task_id,
                run_id=str(task.get("run_id") or ""),
            )
        else:
            raise ValueError(f"unsupported task type: {task_type}")
        complete(task_id, worker, result)
        _trace(
            task,
            "completed",
            worker=worker,
            status="completed",
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        return {"task_id": task_id, "status": "completed"}
    except Exception as exc:  # noqa: BLE001
        error_class = classify_task_error(exc)
        status = fail(task_id, worker, attempts, exc, error_class=error_class)
        _trace(
            task,
            "failed" if status == "failed" else "retry",
            worker=worker,
            status=status,
            duration_ms=int((time.perf_counter() - started) * 1000),
            error=str(exc),
            error_class=error_class,
        )
        return {
            "task_id": task_id,
            "status": status,
            "error": str(exc),
            "error_class": error_class,
        }
    finally:
        stop.set()
        thread.join(timeout=2)


def main(*, once: bool = False, worker: str = "", poll: float = 2.0) -> int:
    worker = worker or f"{socket.gethostname()}-{uuid.uuid4().hex[:6]}"
    while True:
        result = run_once(worker)
        if result:
            logger.info(json.dumps(result, ensure_ascii=False))
        if once:
            return 0
        if not result:
            time.sleep(max(0.5, poll))


if __name__ == "__main__":
    raise SystemExit(main())
