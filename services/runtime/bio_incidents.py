"""K6.5: execution incident classification and repair audit."""

from __future__ import annotations
from services.security.enforcement import require_service_authorization

import hashlib
import json
import uuid
from typing import Any, Callable

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.runtime.bio_cases import BioCaseRegistry
from services.runtime.bio_validation import run_contract_identity

REPAIR_TYPES = {
    "transient_retry", "param_fix", "code_fix", "reference_fix", "data_fix", "infrastructure_fix",
}

_STEP_REGISTRY_FACTORY: Callable[[], Any] | None = None


def configure_step_registry_factory(factory: Callable[[], Any]) -> None:
    """Register the step-registry factory without importing bio_steps here."""
    global _STEP_REGISTRY_FACTORY
    _STEP_REGISTRY_FACTORY = factory


class IncidentError(ValueError):
    def __init__(self, message: str, code: str = "incident_error") -> None:
        super().__init__(message)
        self.code = code


def _row(row) -> dict[str, Any] | None:
    if row is None:
        return None
    value = dict(row)
    for key in ("created_at", "updated_at", "detected_at", "proposed_at", "approved_at", "closed_at"):
        if value.get(key) is not None and hasattr(value[key], "isoformat"):
            value[key] = value[key].isoformat()
    for key in ("log_refs_json", "artifact_refs_json", "evidence_refs_json", "parameter_diff_json", "tests_run_json", "test_results_json"):
        if key in value:
            target = key[:-5]
            value[target] = value.pop(key) or ({} if target == "parameter_diff" else [])
    return value


def classify_error(error_code: str) -> tuple[str, bool]:
    code = str(error_code or "").strip().lower()
    if not code:
        return "unknown", False
    input_terms = ("invalid_", "contract_", "unknown_parameter", "parameter_range", "parameter_enum", "schema_", "missing_")
    if any(term in code for term in input_terms):
        return "input_contract", False
    if any(term in code for term in ("not_approved", "data_locality", "allowlist", "promotion_", "validation_", "gate_")):
        return "admission", False
    if any(term in code for term in ("timeout", "unavailable", "connection", "lease_", "worker_error", "runner_error", "scheduler", "retry")):
        return "transient_infrastructure", True
    if any(term in code for term in ("oom", "out_of_memory", "resource", "quota")):
        return "resource", True
    if any(term in code for term in ("scanpy_step_failed", "tool_error", "code_", "import_", "syntax_", "deterministic")):
        return "deterministic_code", False
    if any(term in code for term in ("data_", "hash_mismatch", "dataset", "checksum")):
        return "data", False
    if any(term in code for term in ("qc_", "result_", "quality")):
        return "qc", False
    if any(term in code for term in ("test_", "validation_failed")):
        return "test_failure", False
    return "unknown", False


def incident_id_for(run_id: str, step_id: str = "", error_code: str = "", attempt: int = 0) -> str:
    raw = f"{run_id}:{step_id}:{error_code}:{attempt}".encode("utf-8")
    return "inc_auto_" + hashlib.sha1(raw).hexdigest()[:16]


def _run(workspace_id: str, run_id: str) -> dict[str, Any] | None:
    if not run_id:
        return None
    with core_connection() as pg:
        set_search_path(pg, "public")
        row = pg.execute(
            "SELECT * FROM experiment_runs WHERE workspace_id=%s AND run_id=%s",
            (workspace_id, run_id),
        ).fetchone()
    return dict(row) if row else None


class IncidentRegistry:
    def get_incident(self, workspace_id: str, incident_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_execution_incidents WHERE workspace_id=%s AND incident_id=%s",
                (workspace_id, incident_id),
            ).fetchone()
        return _row(row)

    def list_incidents(self, workspace_id: str, *, status: str = "") -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            if status:
                rows = pg.execute(
                    "SELECT * FROM bio_execution_incidents WHERE workspace_id=%s AND status=%s ORDER BY created_at DESC",
                    (workspace_id, status),
                ).fetchall()
            else:
                rows = pg.execute(
                    "SELECT * FROM bio_execution_incidents WHERE workspace_id=%s ORDER BY created_at DESC",
                    (workspace_id,),
                ).fetchall()
        return [_row(row) for row in rows if row]

    def list_repairs(self, workspace_id: str, incident_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_repair_records WHERE workspace_id=%s AND incident_id=%s "
                "ORDER BY created_at DESC",
                (workspace_id, incident_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def report(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        error_code = str(payload.get("error_code") or "").strip()
        if not error_code:
            raise IncidentError("error_code is required", "error_code_required")
        run_id = str(payload.get("run_id") or "").strip()
        run = _run(workspace_id, run_id)
        error_class, retryable = classify_error(error_code)
        incident_id = str(payload.get("incident_id") or ("inc_" + uuid.uuid4().hex[:16]))
        case_id = str(payload.get("case_id") or (run.get("case_id") if run else "") or "")
        contract_id, contract_hash = run_contract_identity(run) if run else ("", "")
        status = "triage" if error_class == "unknown" else "open"
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_execution_incidents "
                "(workspace_id,incident_id,case_id,run_id,step_id,phase,error_code,error_class,retryable,message,"
                "log_refs_json,artifact_refs_json,tool_release_id,code_digest,contract_hash,plan_hash,params_hash,site_id,"
                "scheduler_job_id,attempt,detected_by,status,simulation) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (workspace_id,incident_id) DO NOTHING RETURNING *",
                (workspace_id, incident_id, case_id, run_id, str(payload.get("step_id") or ""),
                 str(payload.get("phase") or "execution"), error_code, error_class, retryable,
                 str(payload.get("message") or ""),
                 json.dumps(payload.get("log_refs") or [], ensure_ascii=False),
                 json.dumps(payload.get("artifact_refs") or [], ensure_ascii=False),
                 str(payload.get("tool_release_id") or (run.get("tool_release_id") if run else "") or ""),
                 str(payload.get("code_digest") or (run.get("code_digest") if run else "") or ""),
                 contract_hash, str(payload.get("plan_hash") or (run.get("plan_hash") if run else "") or ""),
                 str(payload.get("params_hash") or ""), str(payload.get("site_id") or (run.get("site_id") if run else "") or ""),
                 str(payload.get("scheduler_job_id") or ""), int(payload.get("attempt") or 1), actor, status,
                 bool(payload.get("simulation"))),
            ).fetchone()
            pg.commit()
        if row is None:
            row = self.get_incident(workspace_id, incident_id)
        return _row(row) or {}

    def add_repair(self, workspace_id: str, actor: str, incident_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        incident = self.get_incident(workspace_id, incident_id)
        if incident is None:
            raise IncidentError("incident not found", "incident_not_found")
        if incident.get("status") == "closed":
            raise IncidentError("incident is already closed", "incident_closed")
        repair_type = str(payload.get("repair_type") or "infrastructure_fix")
        if repair_type not in REPAIR_TYPES:
            raise IncidentError("invalid repair_type", "invalid_repair_type")
        diagnosis = str(payload.get("diagnosis") or "").strip()
        if not diagnosis:
            raise IncidentError("diagnosis is required", "diagnosis_required")
        repair_id = str(payload.get("repair_id") or ("rep_" + uuid.uuid4().hex[:16]))
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_repair_records "
                "(workspace_id,repair_id,incident_id,repair_type,diagnosis,root_cause,evidence_refs_json,proposed_by,"
                "patch_ref,code_derivation_id,parameter_diff_json,tests_run_json,test_results_json,new_plan_hash,"
                "resume_from_checkpoint,status,simulation) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s,'proposed',%s) "
                "ON CONFLICT (workspace_id,repair_id) DO NOTHING RETURNING *",
                (workspace_id, repair_id, incident_id, repair_type, diagnosis, str(payload.get("root_cause") or ""),
                 json.dumps(payload.get("evidence_refs") or [], ensure_ascii=False), actor,
                 str(payload.get("patch_ref") or ""), str(payload.get("code_derivation_id") or ""),
                 json.dumps(payload.get("parameter_diff") or {}, ensure_ascii=False),
                 json.dumps(payload.get("tests_run") or [], ensure_ascii=False),
                 json.dumps(payload.get("test_results") or {}, ensure_ascii=False),
                 str(payload.get("new_plan_hash") or ""), str(payload.get("resume_from_checkpoint") or ""),
                 bool(payload.get("simulation", incident.get("simulation")))),
            ).fetchone()
            pg.execute(
                "UPDATE bio_execution_incidents SET status='repair_proposed', updated_at=now() "
                "WHERE workspace_id=%s AND incident_id=%s AND status<>'closed'",
                (workspace_id, incident_id),
            )
            pg.commit()
        if row is None:
            row = self.get_repair(workspace_id, repair_id)
        return _row(row) or {}

    def get_repair(self, workspace_id: str, repair_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_repair_records WHERE workspace_id=%s AND repair_id=%s",
                (workspace_id, repair_id),
            ).fetchone()
        return _row(row)

    def approve_repair(self, workspace_id: str, actor: str, repair_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        require_service_authorization("write")
        repair = self.get_repair(workspace_id, repair_id)
        if repair is None:
            raise IncidentError("repair not found", "repair_not_found")
        if repair.get("status") == "approved":
            return {"repair": repair}
        if repair.get("status") != "proposed":
            raise IncidentError("repair is not proposed", "repair_not_proposed")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_repair_records SET status='approved', reviewed_by=%s, approved_by=%s, approved_at=now(), "
                "updated_at=now() WHERE workspace_id=%s AND repair_id=%s AND status='proposed' RETURNING *",
                (actor, actor, workspace_id, repair_id),
            ).fetchone()
            pg.execute(
                "UPDATE bio_execution_incidents SET status='repair_approved', updated_at=now() "
                "WHERE workspace_id=%s AND incident_id=%s AND status<>'closed'",
                (workspace_id, repair.get("incident_id")),
            )
            pg.commit()
        review = BioCaseRegistry().add_review(workspace_id, actor, {
            "subject_type": "repair",
            "subject_id": repair_id,
            "verdict": "supported",
            "next_action": str((payload or {}).get("rationale") or "repair approved"),
        })
        return {"repair": _row(row) or {}, "review": review}

    def resume_incident(self, workspace_id: str, user_id: str, incident_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        require_service_authorization("write")
        payload = payload or {}
        incident = self.get_incident(workspace_id, incident_id)
        if incident is None:
            raise IncidentError("incident not found", "incident_not_found")
        if incident.get("status") == "closed":
            raise IncidentError("incident is already closed", "incident_closed")
        source_run_id = str(incident.get("run_id") or "").strip()
        if not source_run_id:
            raise IncidentError("incident has no source run", "run_required")
        with core_connection() as pg:
            set_search_path(pg, "public")
            repair_row = pg.execute(
                "SELECT * FROM bio_repair_records WHERE workspace_id=%s AND incident_id=%s AND status='approved' "
                "ORDER BY approved_at DESC LIMIT 1",
                (workspace_id, incident_id),
            ).fetchone()
        repair = _row(repair_row)
        if repair is None:
            raise IncidentError("incident has no approved repair", "repair_not_approved")
        if _STEP_REGISTRY_FACTORY is None:
            raise IncidentError(
                "step registry is not configured",
                "step_registry_unavailable",
            )
        steps = _STEP_REGISTRY_FACTORY()
        checkpoint_id = str(payload.get("base_checkpoint_id") or repair.get("resume_from_checkpoint") or "").strip()
        if not checkpoint_id or checkpoint_id.lower() in {"true", "latest"}:
            checkpoints = steps.list_checkpoints(workspace_id, source_run_id)
            if not checkpoints:
                raise IncidentError("no checkpoint available for resume", "checkpoint_not_found")
            checkpoint_id = str(checkpoints[-1].get("checkpoint_id") or "")
        if not checkpoint_id:
            raise IncidentError("checkpoint is required for resume", "checkpoint_not_found")
        run = steps.create_branch(workspace_id, user_id, source_run_id, {
            "base_checkpoint_id": checkpoint_id,
            "base_step_id": str(payload.get("base_step_id") or ""),
            "idempotency_key": str(payload.get("idempotency_key") or f"bio:incident:{incident_id}:{checkpoint_id}"),
        })
        with core_connection() as pg:
            set_search_path(pg, "public")
            pg.execute(
                "UPDATE bio_repair_records SET rerun_run_id=%s, updated_at=now() WHERE workspace_id=%s AND repair_id=%s",
                (str(run.get("run_id") or ""), workspace_id, repair.get("repair_id")),
            )
            pg.commit()
        return {"incident": incident, "repair": self.get_repair(workspace_id, str(repair.get("repair_id"))), "run": run}

    def close_incident(self, workspace_id: str, actor: str, incident_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        incident = self.get_incident(workspace_id, incident_id)
        if incident is None:
            raise IncidentError("incident not found", "incident_not_found")
        if incident.get("status") == "closed":
            return {"incident": incident}
        with core_connection() as pg:
            set_search_path(pg, "public")
            repair = pg.execute(
                "SELECT * FROM bio_repair_records WHERE workspace_id=%s AND incident_id=%s AND status='approved' "
                "ORDER BY approved_at DESC LIMIT 1",
                (workspace_id, incident_id),
            ).fetchone()
        if repair is None:
            raise IncidentError("incident has no approved repair", "repair_not_approved")
        repair = _row(repair) or {}
        rerun_run_id = str(payload.get("rerun_run_id") or repair.get("rerun_run_id") or "")
        closure_reason = str(payload.get("closure_reason") or "").strip()
        if rerun_run_id:
            rerun = _run(workspace_id, rerun_run_id)
            if rerun is None:
                raise IncidentError("rerun run not found", "rerun_not_found")
            if str(rerun.get("status") or "") != "completed":
                raise IncidentError("rerun run is not completed", "rerun_not_completed")
        elif not closure_reason:
            raise IncidentError("rerun_run_id or closure_reason is required", "closure_evidence_required")
        resolution = closure_reason or f"resolved by rerun {rerun_run_id}"
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_execution_incidents SET status='closed', resolution=%s, closed_by=%s, closed_at=now(), "
                "updated_at=now() WHERE workspace_id=%s AND incident_id=%s RETURNING *",
                (resolution, actor, workspace_id, incident_id),
            ).fetchone()
            if rerun_run_id:
                pg.execute(
                    "UPDATE bio_repair_records SET rerun_run_id=%s, resolution=%s, status='closed', closed_by=%s, "
                    "closed_at=now(), updated_at=now() WHERE workspace_id=%s AND repair_id=%s",
                    (rerun_run_id, resolution, actor, workspace_id, repair.get("repair_id")),
                )
            else:
                pg.execute(
                    "UPDATE bio_repair_records SET resolution=%s, status='closed', closed_by=%s, closed_at=now(), "
                    "updated_at=now() WHERE workspace_id=%s AND repair_id=%s",
                    (resolution, actor, workspace_id, repair.get("repair_id")),
                )
            pg.commit()
        review = BioCaseRegistry().add_review(workspace_id, actor, {
            "subject_type": "incident",
            "subject_id": incident_id,
            "verdict": "supported",
            "next_action": resolution,
        })
        return {"incident": _row(row) or {}, "repair": self.get_repair(workspace_id, str(repair.get("repair_id"))), "review": review}
