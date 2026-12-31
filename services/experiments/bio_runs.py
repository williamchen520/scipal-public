"""Bio tool registration and queued experiment run creation."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from services.agents.contracts import ArtifactRef
from services.db.pg_pool import core_connection
from services.experiments.tool_registry import ToolRegistry, ToolSpec
from services.governance.audit import append_audit, new_event
from services.runtime.bio_runner import RunRequest
from services.runtime.code_parameters import (
    ParameterDigests,
    compare_parameter_digests,
    effective_parameter_digests,
    extract_from_patch,
)
from services.runtime.code_workspaces import CodeWorkspaceRegistry
from services.runtime.data_policy import validate_run_request
from services.runtime.parameter_memory import parameter_memory_hints
from services.runtime.tool_releases import (
    require_current_release_digests,
    require_runnable_tool,
)
from services.runtime.tool_contracts import ToolContractError, ToolContractRegistry, contract_body
from services.runtime.bio_cases import BioCaseRegistry
from services.runtime.validation_policy import ValidationPolicyError, check_l3_promotion
from services.runtime.bio_workflow import (
    EXECUTION_MODES,
    VALIDATION_TIERS,
    WorkflowContractError,
    contract_hash,
    validate_contract,
)
from services.provenance.analysis_manifest import build_analysis_manifest


class BioRunError(ValueError):
    """Invalid bio tool or run request."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def register_tool(workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
    if not str(workspace_id or "").strip():
        raise BioRunError("workspace_id is required")
    spec = ToolSpec(
        tool_id=str(payload.get("tool_id") or "").strip(),
        version=str(payload.get("version") or "").strip(),
        name=str(payload.get("name") or "").strip(),
        description=str(payload.get("description") or "").strip(),
        engine_ref=str(payload.get("engine_ref") or "").strip(),
        image_digest=str(payload.get("image_digest") or "").strip(),
        entrypoint=str(payload.get("entrypoint") or "").strip(),
        input_schema=payload.get("input_schema") or {},
        output_schema=payload.get("output_schema") or {},
        parameter_schema=payload.get("parameter_schema") or {},
        qc_contract=payload.get("qc_contract") or {},
        resource_profile=payload.get("resource_profile") or {},
        # Client registration may only create a non-runnable draft. Status and
        # release_status are always forced; promotion requires ToolRelease approval.
        status="draft",
        release_status="draft",
        contract_id=str(payload.get("contract_id") or ""),
        contract_hash=str(payload.get("contract_hash") or ""),
    )
    return ToolRegistry().register(workspace_id, spec, actor=actor)


def create_bio_run(workspace_id: str, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    if not str(workspace_id or "").strip() or not str(user_id or "").strip():
        raise BioRunError("workspace_id and user_id are required")
    tool_id = str(payload.get("tool_id") or "").strip()
    tool_version = str(payload.get("tool_version") or "").strip()
    if not tool_id or not tool_version:
        raise BioRunError("tool_id and tool_version are required")
    tool = ToolRegistry().get(workspace_id, tool_id, tool_version)
    if tool is None:
        raise BioRunError("tool is not registered for this workspace")
    require_runnable_tool(tool)
    derivation_id = str(payload.get("code_derivation_id") or tool.get("derivation_id") or "")
    derivation = None
    if derivation_id:
        derivation = CodeWorkspaceRegistry().get_derivation(workspace_id, derivation_id)
        require_current_release_digests(tool, derivation)
    supplied_digest = str(payload.get("parameter_digest") or "")
    tool_digest = str(tool.get("parameter_digest") or "")
    if supplied_digest and tool_digest and supplied_digest != tool_digest:
        raise BioRunError("parameter digest is stale")
    case_id = str(payload.get("case_id") or "").strip()
    task_graph_id = str(payload.get("task_graph_id") or "").strip()
    resolved_plan_hash = str(payload.get("plan_hash") or "").strip()
    if case_id or task_graph_id:
        if not case_id or not task_graph_id:
            raise BioRunError("case_id and task_graph_id must be provided together")
        graph = BioCaseRegistry().get_task_graph(workspace_id, task_graph_id)
        if graph is None:
            raise BioRunError("task graph not found for this workspace")
        if str(graph.get("case_id") or "") != case_id:
            raise BioRunError("task graph does not belong to the case")
        if str(graph.get("status") or "") != "approved":
            raise BioRunError("task graph is not approved")
        graph_hash = str(graph.get("plan_hash") or "")
        if resolved_plan_hash and resolved_plan_hash != graph_hash:
            raise BioRunError("plan_hash does not match the approved task graph")
        resolved_plan_hash = graph_hash
    experiment_id = str(payload.get("experiment_id") or f"bio-{workspace_id}").strip()
    run_id = "bio_" + uuid.uuid4().hex[:16]
    parameters = payload.get("parameters") or {}
    parameter_stale_status = "unknown"
    if derivation:
        try:
            extracted = extract_from_patch(str(derivation.get("patch") or ""))
            current = effective_parameter_digests(
                extracted.parameters, parameters,
            )
            stored = ParameterDigests(
                parameter_digest=str(derivation.get("parameter_digest") or ""),
                critical_parameter_digest=str(derivation.get("critical_parameter_digest") or ""),
                runtime_parameter_digest=str(derivation.get("runtime_parameter_digest") or ""),
            )
            parameter_stale_status = compare_parameter_digests(stored, current)
        except Exception:  # noqa: BLE001 - non-proposal derivation patches have no digest
            parameter_stale_status = "unknown"
    if parameter_stale_status == "stale":
        raise BioRunError("critical parameter digest is stale; revalidation required")
    try:
        contract = ToolContractRegistry().resolve_for_run(workspace_id, tool, parameters)
    except ToolContractError as exc:
        raise BioRunError(str(exc)) from exc
    refs_payload = payload.get("input_artifact_refs") or []
    refs = tuple(
        ArtifactRef(
            artifact_id=str(item.get("artifact_id") or ""),
            sha256=str(item.get("sha256") or ""),
            media_type=str(item.get("media_type") or ""),
            role=str(item.get("role") or "input"),
        )
        for item in refs_payload
        if isinstance(item, dict)
    )
    execution_mode = str(payload.get("execution_mode") or "straight_through")
    if execution_mode not in EXECUTION_MODES:
        raise BioRunError("invalid execution mode")
    workflow_contract = payload.get("workflow_contract")
    workflow_digest = ""
    if workflow_contract is not None:
        try:
            workflow_contract = validate_contract(workflow_contract)
            workflow_digest = contract_hash(workflow_contract)
        except WorkflowContractError as exc:
            raise BioRunError(str(exc)) from exc
    workflow_contract_hash = str(payload.get("workflow_contract_hash") or workflow_digest)
    if workflow_contract_hash and workflow_digest and workflow_contract_hash != workflow_digest:
        raise BioRunError("workflow_contract_hash does not match workflow_contract")
    base_step_id = str(payload.get("base_step_id") or "")
    base_checkpoint_id = str(payload.get("base_checkpoint_id") or "")
    validation_tier = str(payload.get("validation_tier") or "L1").strip().upper()
    if validation_tier not in VALIDATION_TIERS:
        raise BioRunError("invalid validation tier")
    code_digest = str(payload.get("code_digest") or "")
    environment_digest = str(payload.get("environment_digest") or "")
    evidence_digest = str(payload.get("evidence_digest") or "")
    for field, supplied in (
        ("code_digest", code_digest),
        ("environment_digest", environment_digest),
        ("evidence_digest", evidence_digest),
    ):
        expected = str(tool.get(field) or "")
        if supplied and expected and supplied != expected:
            raise BioRunError(f"{field} is stale")
    sampling_manifest_id = str(payload.get("sampling_manifest_id") or "")
    validation_id = str(payload.get("validation_id") or "")
    parameter_set_id = str(payload.get("parameter_set_id") or ("ps_" + uuid.uuid4().hex[:12]))
    parameter_version = str(payload.get("parameter_version") or "v1")
    request = RunRequest(
        run_id=run_id,
        workspace_id=workspace_id,
        experiment_id=experiment_id,
        tool_id=tool_id,
        tool_version=tool_version,
        engine_ref=str(tool.get("engine_ref") or ""),
        image_digest=str(tool.get("image_digest") or ""),
        container_image=str(tool.get("container_image") or ""),
        parameter_set_id=parameter_set_id,
        parameter_version=parameter_version,
        parameters=parameters,
        input_artifact_refs=refs,
        data_class=str(payload.get("data_class") or "raw"),
        idempotency_key=str(payload.get("idempotency_key") or f"bio:{run_id}"),
        correlation_id=str(payload.get("correlation_id") or f"bio:{run_id}"),
    )
    validate_run_request(request, tool)
    if validation_tier == "L3":
        if not validation_id or not code_digest or not resolved_plan_hash:
            raise BioRunError("L3 run requires validation_id, code_digest and plan_hash")
        with core_connection() as pg:
            row = pg.execute(
                "SELECT * FROM bio_validation_records WHERE workspace_id=%s AND validation_id=%s",
                (workspace_id, validation_id),
            ).fetchone()
        if row is None:
            raise BioRunError("validation record not found")
        record = dict(row)
        try:
            check_l3_promotion(
                record, code_digest=code_digest, plan_hash=resolved_plan_hash,
                sampling_manifest_id=sampling_manifest_id,
                contract_id=str(contract.get("contract_id") or "") if contract else "",
                contract_hash=str(contract.get("contract_hash") or "") if contract else "",
                tool_id=tool_id, tool_version=tool_version,
            )
        except ValidationPolicyError as exc:
            raise BioRunError(str(exc)) from exc
    planned: dict[str, Any] = {"parameters": request.parameters}
    data_path = str(payload.get("data_path") or "").strip()
    if data_path:
        planned["data_path"] = data_path
    planned["parameter_stale_check"] = {"status": parameter_stale_status}
    planned["parameter_digests"] = {
        "parameter_digest": str(tool.get("parameter_digest") or ""),
        "critical_parameter_digest": str(tool.get("critical_parameter_digest") or ""),
        "runtime_parameter_digest": str(tool.get("runtime_parameter_digest") or ""),
    }
    planned["release_digests"] = {
        "code_digest": str(tool.get("code_digest") or code_digest),
        "environment_digest": str(tool.get("environment_digest") or environment_digest),
        "evidence_digest": str(tool.get("evidence_digest") or evidence_digest),
    }
    if contract:
        planned["tool_contract"] = {
            "contract_id": contract.get("contract_id"),
            "contract_hash": contract.get("contract_hash"),
            "critical_parameters": list(contract_body(contract).get("critical_parameters") or []),
        }
    skill_refs = payload.get("skill_refs") or []
    if not isinstance(skill_refs, list):
        raise BioRunError("skill_refs must be a list")
    skill_bindings: list[dict[str, Any]] = []
    if skill_refs:
        from services.runtime.skill_versioning import resolve_skill_bindings
        from services.runtime.tool_inspection_memory import ToolInspectionMemoryStore

        try:
            skill_bindings = resolve_skill_bindings(
                ToolInspectionMemoryStore(),
                workspace_id,
                skill_refs,
                tool_id=tool_id,
                tool_version=tool_version,
            )
        except Exception as exc:
            raise BioRunError(str(exc)) from exc
        planned["skills"] = skill_bindings
    planned["analysis_manifest"] = build_analysis_manifest(
        workspace_id=workspace_id,
        run_id=run_id,
        experiment_id=experiment_id,
        actor_id=user_id,
        tool_id=tool_id,
        tool_version=tool_version,
        tool_contract_id=str(contract.get("contract_id") or "") if contract else "",
        tool_contract_hash=str(contract.get("contract_hash") or "") if contract else "",
        code_version=str(tool.get("version") or tool_version),
        database_versions=payload.get("database_versions") or {},
        parameters=request.parameters,
        random_seed=payload.get("random_seed"),
        input_artifact_refs=refs,
        code_digest=str(tool.get("code_digest") or code_digest),
        environment_digest=str(tool.get("environment_digest") or environment_digest),
        evidence_digest=str(tool.get("evidence_digest") or evidence_digest),
        image_digest=str(tool.get("image_digest") or ""),
        parameter_set_id=parameter_set_id,
        parameter_version=parameter_version,
        runtime_digest=str(tool.get("environment_digest") or environment_digest),
        skills=skill_bindings,
    )
    if workflow_contract is not None:
        planned["workflow_contract"] = workflow_contract
        planned["workflow_contract_hash"] = workflow_contract_hash
    try:
        data_asset_ids = payload.get("data_asset_ids") or []
        dataset_id = (
            str(data_asset_ids[0])
            if isinstance(data_asset_ids, (list, tuple)) and data_asset_ids
            else experiment_id
        )
        memory_hints = parameter_memory_hints(
            workspace_id, tool_id, dataset_id, request.parameters.keys(),
        )
        if memory_hints:
            planned["parameter_memory"] = memory_hints
    except Exception:  # noqa: BLE001 - memory hints must not block run creation
        pass
    now = _now()
    with core_connection() as pg:
        existing = pg.execute(
            "SELECT * FROM experiment_runs WHERE workspace_id=%s AND idempotency_key=%s",
            (workspace_id, request.idempotency_key),
        ).fetchone()
        if existing:
            return dict(existing)
        parent_run_id = str(payload.get("parent_run_id") or "").strip()
        run_version = int(payload.get("run_version") or 1)
        if parent_run_id:
            parent = pg.execute(
                "SELECT run_version FROM experiment_runs WHERE workspace_id=%s AND run_id=%s",
                (workspace_id, parent_run_id),
            ).fetchone()
            if parent:
                run_version = int(parent.get("run_version") or 1) + 1
        pg.execute(
            "INSERT INTO experiment_runs "
            "(run_id,protocol_id,experiment_id,workspace_id,owner_user_id,title,status,"
            "planned_json,actual_json,created_at,updated_at,tool_id,tool_version,engine_ref,"
            "image_digest,container_image,parameter_set_id,parameter_version,data_class,input_artifact_refs,"
            "idempotency_key,correlation_id,runner_kind,attempts,"
            "case_id,task_graph_id,plan_hash,run_version,site_id,data_asset_ids,code_derivation_id,tool_release_id,"
            "workflow_contract_hash,execution_mode,base_step_id,base_checkpoint_id,"
            "code_digest,sampling_manifest_id,validation_tier,validation_id) "
            "VALUES (%s,%s,%s,%s,%s,%s,'queued',%s,'{}',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,0,"
            "%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (workspace_id, idempotency_key) WHERE idempotency_key IS NOT NULL DO NOTHING",
            (
                run_id, experiment_id, experiment_id, workspace_id, user_id,
                str(payload.get("title") or f"{tool_id}@{tool_version}"),
                json.dumps(planned, ensure_ascii=False), now, now,
                tool_id, tool_version, request.engine_ref, request.image_digest,
                request.container_image, parameter_set_id, parameter_version, request.data_class,
                json.dumps(refs_payload, ensure_ascii=False), request.idempotency_key,
                request.correlation_id, "nextflow" if request.engine_ref.startswith("nextflow:") else "",
                case_id, task_graph_id, resolved_plan_hash, run_version,
                str(payload.get("site_id") or ""), json.dumps(payload.get("data_asset_ids") or [], ensure_ascii=False),
                str(payload.get("code_derivation_id") or ""),
                str(payload.get("tool_release_id") or f"{tool_id}@{tool_version}"),
                workflow_contract_hash, execution_mode, base_step_id, base_checkpoint_id,
                code_digest, sampling_manifest_id, validation_tier, validation_id,
            ),
        )
        if parameter_stale_status == "stale_warning":
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="experiment_run",
                aggregate_id=run_id,
                action="bio.run.parameter_stale_warning",
                result="succeeded",
                actor_id=user_id,
                object_digest=str(tool.get("image_digest") or ""),
                parameter_digest=str(tool.get("parameter_digest") or ""),
                metadata={
                    "run_id": run_id,
                    "tool_id": tool_id,
                    "tool_version": tool_version,
                    "stale_status": parameter_stale_status,
                },
            ))
        pg.commit()
        row = pg.execute(
            "SELECT * FROM experiment_runs WHERE run_id=%s", (run_id,)
        ).fetchone()
        if row is None:
            row = pg.execute(
                "SELECT * FROM experiment_runs WHERE workspace_id=%s AND idempotency_key=%s",
                (workspace_id, request.idempotency_key),
            ).fetchone()
    return dict(row)


def get_bio_run(run_id: str, workspace_id: str, user_id: str) -> dict[str, Any] | None:
    with core_connection() as pg:
        row = pg.execute(
            "SELECT * FROM experiment_runs WHERE run_id=%s AND workspace_id=%s",
            (run_id, workspace_id),
        ).fetchone()
        if not row:
            return None
        events = pg.execute(
            "SELECT id,kind,payload_json,idempotency_key,created_at,published_at "
            "FROM experiment_run_events WHERE run_id=%s ORDER BY id",
            (run_id,),
        ).fetchall()
    result = dict(row)
    result["events"] = [dict(event) for event in events]
    return result


def list_tools(workspace_id: str, status: str = "") -> list[dict[str, Any]]:
    return ToolRegistry().list(workspace_id, status)
