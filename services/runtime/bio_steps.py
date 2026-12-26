"""S1.1: resumable bio run steps, checkpoints and branch creation."""

from __future__ import annotations
from services.security.enforcement import require_service_authorization

import hashlib
import json
import time
import uuid
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.governance.audit import append_audit, new_event
from services.provenance.analysis_manifest import finalize_analysis_manifest
from services.runtime.bio_cases import BioCaseRegistry
from services.runtime.bio_workflow import EXECUTION_MODES, WorkflowContractError, contract_hash, validate_contract


class BioStepError(ValueError):
    def __init__(self, message: str, code: str = "bio_step_error") -> None:
        super().__init__(message)
        self.code = code


def _row(row) -> dict[str, Any] | None:
    if row is None:
        return None
    value = dict(row)
    for key in ("created_at", "started_at", "finished_at", "updated_at"):
        if value.get(key) is not None and hasattr(value[key], "isoformat"):
            value[key] = value[key].isoformat()
    for key in ("inputs_json", "outputs_json", "metrics_json", "artifact_refs"):
        if key in value:
            target = "inputs" if key == "inputs_json" else "outputs" if key == "outputs_json" else "metrics" if key == "metrics_json" else "artifact_refs"
            value[target] = value.pop(key) or ({} if target in {"inputs", "outputs", "metrics"} else [])
    return value


def _json_obj(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except ValueError:
            return {}
    return {}


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except ValueError:
            return []
    return []


def _merge_step_results(
    step_rows: list[dict[str, Any]],
    checkpoint_rows: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Aggregate completed-step metrics and output artifacts for a run."""
    metrics: dict[str, Any] = {}
    for row in step_rows:
        metrics.update(_json_obj(row.get("metrics_json")))
    refs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in checkpoint_rows:
        for item in _json_list(row.get("artifact_refs")):
            if not isinstance(item, dict):
                continue
            if str(item.get("role") or "") not in {"output", "result"}:
                continue
            artifact_id = str(item.get("artifact_id") or "").strip()
            key = artifact_id or json.dumps(item, ensure_ascii=False, sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            refs.append(dict(item))
    return metrics, refs


def _run(workspace_id: str, run_id: str) -> dict[str, Any] | None:
    with core_connection() as pg:
        set_search_path(pg, "public")
        row = pg.execute(
            "SELECT * FROM experiment_runs WHERE workspace_id=%s AND run_id=%s",
            (workspace_id, run_id),
        ).fetchone()
    return dict(row) if row else None


def _step_id(run_id: str, node_id: str) -> str:
    digest = hashlib.sha1(f"{run_id}:{node_id}".encode("utf-8")).hexdigest()[:10]
    return f"step_{node_id}_{digest}"


def run_status_from_steps(statuses: list[str]) -> str | None:
    """Return completed only when every persisted step is complete."""
    if not statuses:
        return None
    if all(str(status) == "completed" for status in statuses):
        return "completed"
    return None


def _finalize_run_if_complete(pg, workspace_id: str, run_id: str) -> bool:
    rows = pg.execute(
        "SELECT status FROM bio_run_steps WHERE workspace_id=%s AND run_id=%s",
        (workspace_id, run_id),
    ).fetchall()
    target = run_status_from_steps([str(row["status"] or "") for row in rows])
    if target != "completed":
        return False
    current = pg.execute(
        "SELECT status FROM experiment_runs WHERE workspace_id=%s AND run_id=%s",
        (workspace_id, run_id),
    ).fetchone()
    if current is None or str(current["status"] or "") in {"completed", "failed", "cancelled"}:
        return False
    step_rows = pg.execute(
        "SELECT metrics_json FROM bio_run_steps "
        "WHERE workspace_id=%s AND run_id=%s AND status='completed' "
        "ORDER BY sequence, created_at",
        (workspace_id, run_id),
    ).fetchall()
    checkpoint_rows = pg.execute(
        "SELECT artifact_refs FROM bio_run_checkpoints "
        "WHERE workspace_id=%s AND run_id=%s ORDER BY created_at",
        (workspace_id, run_id),
    ).fetchall()
    metrics, artifact_refs = _merge_step_results(
        [dict(row) for row in step_rows],
        [dict(row) for row in checkpoint_rows],
    )
    planned_row = pg.execute(
        "SELECT planned_json FROM experiment_runs WHERE workspace_id=%s AND run_id=%s",
        (workspace_id, run_id),
    ).fetchone()
    planned = {}
    if planned_row:
        try:
            planned = json.loads(planned_row["planned_json"] or "{}")
        except (TypeError, ValueError):
            planned = {}
    manifest_hash_value = ""
    manifest = planned.get("analysis_manifest") if isinstance(planned, dict) else None
    if isinstance(manifest, dict):
        updated_manifest = finalize_analysis_manifest(
            manifest,
            output_artifact_refs=artifact_refs,
        )
        planned["analysis_manifest"] = updated_manifest
        manifest_hash_value = str(updated_manifest.get("manifest_hash") or "")
        pg.execute(
            "UPDATE experiment_runs SET status='completed', "
            "metrics_json=%s::jsonb, artifact_refs=%s::jsonb, planned_json=%s::jsonb, "
            "ended_at=COALESCE(ended_at,%s), updated_at=now() "
            "WHERE workspace_id=%s AND run_id=%s",
            (
                json.dumps(metrics, ensure_ascii=False),
                json.dumps(artifact_refs, ensure_ascii=False),
                json.dumps(planned, ensure_ascii=False),
                time.strftime("%Y-%m-%dT%H:%M:%S"),
                workspace_id,
                run_id,
            ),
        )
    else:
        pg.execute(
            "UPDATE experiment_runs SET status='completed', "
            "metrics_json=%s::jsonb, artifact_refs=%s::jsonb, "
            "ended_at=COALESCE(ended_at,%s), updated_at=now() "
            "WHERE workspace_id=%s AND run_id=%s",
            (
                json.dumps(metrics, ensure_ascii=False),
                json.dumps(artifact_refs, ensure_ascii=False),
                time.strftime("%Y-%m-%dT%H:%M:%S"),
                workspace_id,
                run_id,
            ),
        )
    pg.execute(
        "INSERT INTO experiment_run_events (run_id, kind, payload_json, idempotency_key) "
        "VALUES (%s,%s,%s::jsonb,%s) ON CONFLICT (run_id, idempotency_key) DO NOTHING",
        (run_id, "completed", json.dumps({
            "status": "completed",
            "source": "steps",
            **({"analysis_manifest_hash": manifest_hash_value} if manifest_hash_value else {}),
        }, ensure_ascii=False),
         "steps:completed"),
    )
    return True


class BioStepRegistry:
    def reconcile_run_status(self, workspace_id: str, run_id: str) -> dict[str, Any]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            changed = _finalize_run_if_complete(pg, workspace_id, run_id)
            pg.commit()
        return {"run_id": run_id, "changed": changed, "run": _run(workspace_id, run_id)}

    def list_steps(self, workspace_id: str, run_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_run_steps WHERE workspace_id=%s AND run_id=%s ORDER BY sequence, created_at",
                (workspace_id, run_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def get_step(self, workspace_id: str, run_id: str, step_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_run_steps WHERE workspace_id=%s AND run_id=%s AND step_id=%s",
                (workspace_id, run_id, step_id),
            ).fetchone()
        return _row(row)

    def list_checkpoints(self, workspace_id: str, run_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_run_checkpoints WHERE workspace_id=%s AND run_id=%s ORDER BY created_at",
                (workspace_id, run_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def initialize_steps(self, workspace_id: str, run_id: str, contract: dict[str, Any]) -> list[dict[str, Any]]:
        require_service_authorization("write")
        try:
            value = validate_contract(contract)
            digest = contract_hash(value)
        except WorkflowContractError as exc:
            raise BioStepError(str(exc), exc.code) from exc
        run = _run(workspace_id, run_id)
        if run is None:
            raise BioStepError("run not found", "run_not_found")
        existing = self.list_steps(workspace_id, run_id)
        if existing:
            if str(run.get("workflow_contract_hash") or "") not in {"", digest}:
                raise BioStepError("workflow contract hash does not match run", "workflow_contract_conflict")
            return existing
        nodes = value["nodes"]
        with core_connection() as pg:
            set_search_path(pg, "public")
            for index, node in enumerate(nodes):
                gate_policy = str(node.get("gate_policy") or "none")
                gate_status = "required" if gate_policy == "approve_before" else "not_required"
                pg.execute(
                    "INSERT INTO bio_run_steps "
                    "(workspace_id,run_id,step_id,node_id,sequence,status,gate_policy,gate_status,"
                    "code_release_id,code_digest) VALUES (%s,%s,%s,%s,%s,'pending',%s,%s,%s,%s) "
                    "ON CONFLICT (workspace_id,step_id) DO NOTHING",
                    (workspace_id, run_id, _step_id(run_id, str(node["node_id"])), str(node["node_id"]),
                     index, gate_policy, gate_status, str(node.get("code_release_id") or ""),
                     str(node.get("code_digest") or "")),
                )
            pg.execute(
                "UPDATE experiment_runs SET workflow_contract_hash=%s, execution_mode=%s, updated_at=now() "
                "WHERE workspace_id=%s AND run_id=%s",
                (digest, value["mode"], workspace_id, run_id),
            )
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="bio_run",
                aggregate_id=run_id,
                action="bio.steps.initialized",
                result="succeeded",
                actor_id="system",
                run_id=run_id,
                object_digest=digest,
                metadata={"steps_count": len(nodes), "execution_mode": value["mode"]},
            ))
            pg.commit()
        return self.list_steps(workspace_id, run_id)

    def approve_step(self, workspace_id: str, actor: str, run_id: str, step_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        require_service_authorization("write")
        step = self.get_step(workspace_id, run_id, step_id)
        if step is None:
            raise BioStepError("step not found", "step_not_found")
        if step.get("gate_policy") not in {"approve_before", "review_after"}:
            raise BioStepError("step has no human gate", "step_gate_not_required")
        if step.get("gate_status") == "approved":
            return {"step": step}
        if step.get("gate_status") != "required":
            raise BioStepError("step gate is not awaiting approval", "step_gate_not_required")
        if step.get("gate_policy") == "review_after" and step.get("status") != "awaiting_approval":
            raise BioStepError("step result is not awaiting review", "step_not_awaiting_review")
        new_status = "completed" if step.get("gate_policy") == "review_after" else step.get("status")
        with core_connection() as pg:
            set_search_path(pg, "public")
            pg.execute(
                "UPDATE bio_run_steps SET gate_status='approved', status=%s, updated_at=now() "
                "WHERE workspace_id=%s AND run_id=%s AND step_id=%s",
                (new_status, workspace_id, run_id, step_id),
            )
            finalized = _finalize_run_if_complete(pg, workspace_id, run_id)
            if not finalized:
                pg.execute(
                    "UPDATE experiment_runs SET status='queued', lease_until=NULL, "
                    "updated_at=now() WHERE workspace_id=%s AND run_id=%s "
                    "AND status='waiting_human'",
                    (workspace_id, run_id),
                )
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="bio_run",
                aggregate_id=run_id,
                action="bio.step.approved",
                result="succeeded",
                actor_id=actor,
                actor_type="human",
                run_id=run_id,
                checkpoint_id=str(step.get("checkpoint_id") or ""),
                gate_id="human_step_gate",
                rule_id=str(step.get("gate_policy") or "step_gate"),
                gate_status="PASS",
                metadata={
                    "step_id": step_id,
                    "new_status": new_status,
                    "rationale": str((payload or {}).get("rationale") or ""),
                },
            ))
            pg.commit()
        review_payload = {
            "subject_type": "run_step",
            "subject_id": step_id,
            "verdict": "supported",
            "next_action": str((payload or {}).get("rationale") or "approved"),
        }
        review = BioCaseRegistry().add_review(workspace_id, actor, review_payload)
        trace = None
        run = _run(workspace_id, run_id)
        if run and str(run.get("case_id") or "").strip():
            trace = BioCaseRegistry().add_decision_trace(workspace_id, actor, {
                "case_id": run.get("case_id"),
                "actor": actor,
                "decision_type": "step_approved",
                "subject_id": step_id,
                "input_refs": [{"step_id": step_id, "gate_policy": step.get("gate_policy")}],
                "output_refs": [{"status": new_status}],
                "rationale": str((payload or {}).get("rationale") or ""),
            })
        return {"step": self.get_step(workspace_id, run_id, step_id), "review": review, "decision_trace": trace}

    def start_step(self, workspace_id: str, run_id: str, step_id: str) -> dict[str, Any]:
        require_service_authorization("write")
        step = self.get_step(workspace_id, run_id, step_id)
        if step is None:
            raise BioStepError("step not found", "step_not_found")
        if step.get("gate_policy") == "approve_before" and step.get("gate_status") != "approved":
            raise BioStepError("step gate is not approved", "step_gate_required")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_run_steps SET status='running', started_at=COALESCE(started_at, now()), updated_at=now() "
                "WHERE workspace_id=%s AND run_id=%s AND step_id=%s AND status='pending' RETURNING *",
                (workspace_id, run_id, step_id),
            ).fetchone()
            pg.commit()
        if row is None:
            raise BioStepError("step cannot be started in its current state", "step_not_pending")
        return _row(row) or {}

    def record_checkpoint(self, workspace_id: str, run_id: str, step_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        step = self.get_step(workspace_id, run_id, step_id)
        if step is None:
            raise BioStepError("step not found", "step_not_found")
        if step.get("gate_policy") == "approve_before" and step.get("gate_status") != "approved":
            raise BioStepError("step gate is not approved", "step_gate_required")
        checkpoint_id = str(payload.get("checkpoint_id") or ("ckpt_" + uuid.uuid4().hex[:16]))
        gate_policy = str(step.get("gate_policy") or "none")
        new_status = "awaiting_approval" if gate_policy == "review_after" else "completed"
        new_gate_status = "required" if gate_policy == "review_after" else step.get("gate_status")
        with core_connection() as pg:
            set_search_path(pg, "public")
            pg.execute(
                "INSERT INTO bio_run_checkpoints "
                "(workspace_id,checkpoint_id,run_id,step_id,node_id,storage_site_id,storage_path,state_digest,artifact_refs) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb) ON CONFLICT (workspace_id,checkpoint_id) DO NOTHING",
                (workspace_id, checkpoint_id, run_id, step_id, step.get("node_id") or "",
                 str(payload.get("storage_site_id") or ""), str(payload.get("storage_path") or ""),
                 str(payload.get("state_digest") or ""), json.dumps(payload.get("artifact_refs") or [], ensure_ascii=False)),
            )
            row = pg.execute(
                "UPDATE bio_run_steps SET checkpoint_id=%s, status=%s, gate_status=%s, "
                "outputs_json=%s::jsonb, metrics_json=%s::jsonb, finished_at=now(), updated_at=now() "
                "WHERE workspace_id=%s AND run_id=%s AND step_id=%s RETURNING *",
                (checkpoint_id, new_status, new_gate_status,
                 json.dumps(payload.get("outputs") or {}, ensure_ascii=False),
                 json.dumps(payload.get("metrics") or {}, ensure_ascii=False), workspace_id, run_id, step_id),
            ).fetchone()
            _finalize_run_if_complete(pg, workspace_id, run_id)
            append_audit(pg, new_event(
                workspace_id=workspace_id,
                aggregate_type="bio_run",
                aggregate_id=run_id,
                action="bio.checkpoint.created",
                result="succeeded",
                actor_id="system",
                run_id=run_id,
                checkpoint_id=checkpoint_id,
                object_digest=str(payload.get("state_digest") or ""),
                metadata={
                    "step_id": step_id,
                    "node_id": str(step.get("node_id") or ""),
                    "artifact_refs_count": len(payload.get("artifact_refs") or []),
                },
            ))
            pg.commit()
        return _row(row) or {}

    def fail_step(self, workspace_id: str, run_id: str, step_id: str, error_code: str, error_message: str) -> dict[str, Any]:
        require_service_authorization("write")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_run_steps SET status='failed', error_code=%s, error_message=%s, finished_at=now(), updated_at=now() "
                "WHERE workspace_id=%s AND run_id=%s AND step_id=%s RETURNING *",
                (str(error_code), str(error_message)[:1000], workspace_id, run_id, step_id),
            ).fetchone()
            pg.commit()
        if row is None:
            raise BioStepError("step not found", "step_not_found")
        try:
            from services.runtime.bio_incidents import IncidentRegistry, incident_id_for
            IncidentRegistry().report(workspace_id, "system", {
                "run_id": run_id, "step_id": step_id, "phase": "step",
                "error_code": str(error_code), "message": str(error_message)[:1000],
                "incident_id": incident_id_for(run_id, step_id, str(error_code)),
            })
        except Exception:  # noqa: BLE001 - incident audit must not hide step failure
            pass
        return _row(row) or {}

    def create_branch(self, workspace_id: str, user_id: str, source_run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        from services.experiments.bio_runs import create_bio_run, get_bio_run

        source = get_bio_run(source_run_id, workspace_id, user_id)
        if source is None:
            raise BioStepError("source run not found", "run_not_found")
        base_step_id = str(payload.get("base_step_id") or "").strip()
        base_checkpoint_id = str(payload.get("base_checkpoint_id") or "").strip()
        checkpoint = None
        if base_step_id:
            step = self.get_step(workspace_id, source_run_id, base_step_id)
            if step is None:
                raise BioStepError("base step not found", "step_not_found")
            if step.get("gate_status") == "required" and step.get("gate_policy") in {"review_after", "approve_before"}:
                raise BioStepError("base step gate is not approved", "step_gate_required")
            if not base_checkpoint_id:
                base_checkpoint_id = str(step.get("checkpoint_id") or "")
        if base_checkpoint_id:
            with core_connection() as pg:
                set_search_path(pg, "public")
                row = pg.execute(
                    "SELECT * FROM bio_run_checkpoints WHERE workspace_id=%s AND run_id=%s AND checkpoint_id=%s",
                    (workspace_id, source_run_id, base_checkpoint_id),
                ).fetchone()
            checkpoint = _row(row)
            if checkpoint is None:
                raise BioStepError("base checkpoint not found", "checkpoint_not_found")
        planned = _json_obj(source.get("planned_json"))
        merged = {
            "case_id": source.get("case_id"),
            "task_graph_id": source.get("task_graph_id"),
            "plan_hash": source.get("plan_hash"),
            "tool_id": source.get("tool_id"),
            "tool_version": source.get("tool_version"),
            "parameters": planned.get("parameters") or {},
            "site_id": source.get("site_id"),
            "data_asset_ids": source.get("data_asset_ids") or [],
            "code_derivation_id": source.get("code_derivation_id") or "",
            "tool_release_id": source.get("tool_release_id") or "",
            "data_class": source.get("data_class") or "raw",
            "title": source.get("title") or "",
            "parent_run_id": source_run_id,
            "base_step_id": base_step_id,
            "base_checkpoint_id": base_checkpoint_id,
            "execution_mode": str(payload.get("execution_mode") or source.get("execution_mode") or "straight_through"),
            "workflow_contract_hash": source.get("workflow_contract_hash") or "",
            "code_digest": source.get("code_digest") or "",
            "sampling_manifest_id": source.get("sampling_manifest_id") or "",
            "validation_tier": source.get("validation_tier") or "L1",
            "validation_id": source.get("validation_id") or "",
            "input_artifact_refs": (checkpoint.get("artifact_refs") if checkpoint else None) or source.get("input_artifact_refs") or [],
            "idempotency_key": str(payload.get("idempotency_key") or f"bio:branch:{source_run_id}:{base_checkpoint_id}:{uuid.uuid4().hex[:8]}"),
        }
        if merged["execution_mode"] not in EXECUTION_MODES:
            raise BioStepError("invalid execution mode", "invalid_workflow_mode")
        try:
            return create_bio_run(workspace_id, user_id, merged)
        except Exception as exc:
            raise BioStepError(str(exc), "branch_create_failed") from exc


from services.runtime.bio_incidents import configure_step_registry_factory

configure_step_registry_factory(BioStepRegistry)
