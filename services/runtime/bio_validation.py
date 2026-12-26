"""S2: validation records and promotion approval."""

from __future__ import annotations
from services.security.enforcement import require_service_authorization

import json
import uuid
from typing import Any

from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path
from services.runtime.bio_cases import BioCaseRegistry
from services.runtime.bio_sampling import SamplingRegistry
from services.runtime.bio_workflow import VALIDATION_TIERS
from services.runtime.validation_sensitivity import SensitivityError, normalize_sensitivity


def run_contract_identity(run: dict[str, Any]) -> tuple[str, str]:
    planned = run.get("planned_json")
    if isinstance(planned, str):
        try:
            planned = json.loads(planned)
        except Exception:  # noqa: BLE001
            planned = {}
    if not isinstance(planned, dict):
        planned = {}
    tool_contract = planned.get("tool_contract") or {}
    if not isinstance(tool_contract, dict):
        tool_contract = {}
    return str(tool_contract.get("contract_id") or ""), str(tool_contract.get("contract_hash") or "")


class ValidationError(ValueError):
    def __init__(self, message: str, code: str = "validation_error") -> None:
        super().__init__(message)
        self.code = code


def _row(row) -> dict[str, Any] | None:
    if row is None:
        return None
    value = dict(row)
    for key in ("created_at", "approved_at"):
        if value.get(key) is not None and hasattr(value[key], "isoformat"):
            value[key] = value[key].isoformat()
    for key in ("metrics_json", "test_report_json", "sensitivity_json"):
        if key in value:
            target = "metrics" if key == "metrics_json" else "test_report" if key == "test_report_json" else "sensitivity"
            value[target] = value.pop(key) or ([] if target == "sensitivity" else {})
    return value


def _tier(value: Any) -> str:
    tier = str(value or "L2").strip().upper()
    if tier not in VALIDATION_TIERS:
        raise ValidationError("invalid validation tier", "invalid_validation_tier")
    return tier


def _run(workspace_id: str, run_id: str) -> dict[str, Any] | None:
    with core_connection() as pg:
        set_search_path(pg, "public")
        row = pg.execute(
            "SELECT * FROM experiment_runs WHERE workspace_id=%s AND run_id=%s",
            (workspace_id, run_id),
        ).fetchone()
    return dict(row) if row else None


class ValidationRegistry:
    def get_validation(self, workspace_id: str, validation_id: str) -> dict[str, Any] | None:
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "SELECT * FROM bio_validation_records WHERE workspace_id=%s AND validation_id=%s",
                (workspace_id, validation_id),
            ).fetchone()
        return _row(row)

    def list_validations(self, workspace_id: str, case_id: str) -> list[dict[str, Any]]:
        with core_connection() as pg:
            set_search_path(pg, "public")
            rows = pg.execute(
                "SELECT * FROM bio_validation_records WHERE workspace_id=%s AND case_id=%s ORDER BY created_at DESC",
                (workspace_id, case_id),
            ).fetchall()
        return [_row(row) for row in rows if row]

    def create_validation(self, workspace_id: str, actor: str, payload: dict[str, Any]) -> dict[str, Any]:
        require_service_authorization("write")
        run_id = str(payload.get("run_id") or "").strip()
        run = _run(workspace_id, run_id) if run_id else None
        if run is None:
            raise ValidationError("run not found", "run_not_found")
        case_id = str(run.get("case_id") or "").strip()
        if not case_id:
            raise ValidationError("run has no case", "case_not_found")
        tier = _tier(payload.get("tier") or run.get("validation_tier"))
        sampling_manifest_id = str(payload.get("sampling_manifest_id") or run.get("sampling_manifest_id") or "")
        if not sampling_manifest_id:
            raise ValidationError("sampling_manifest_id is required", "sampling_manifest_required")
        manifest = SamplingRegistry().get_manifest(workspace_id, sampling_manifest_id)
        if manifest is None:
            raise ValidationError("sampling manifest not found", "sampling_manifest_not_found")
        if str(manifest.get("case_id") or "") != case_id:
            raise ValidationError("sampling manifest does not belong to this case", "sampling_manifest_case_mismatch")
        validation_id = str(payload.get("validation_id") or ("val_" + uuid.uuid4().hex[:16]))
        metrics = payload.get("metrics") or {}
        test_report = payload.get("test_report") or {}
        if not isinstance(metrics, dict) or not isinstance(test_report, dict):
            raise ValidationError("metrics and test_report must be objects", "invalid_validation_payload")
        try:
            sensitivity = normalize_sensitivity(payload.get("sensitivity"))
        except SensitivityError as exc:
            raise ValidationError(str(exc), exc.code) from exc
        contract_id, contract_hash = run_contract_identity(run)
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "INSERT INTO bio_validation_records "
                "(workspace_id,validation_id,case_id,tier,run_id,code_digest,plan_hash,sampling_manifest_id,"
                "contract_id,contract_hash,tool_id,tool_version,sensitivity_json,metrics_json,test_report_json,status,created_by) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,'awaiting_approval',%s) "
                "ON CONFLICT (workspace_id,validation_id) DO NOTHING RETURNING *",
                (workspace_id, validation_id, case_id, tier, run_id,
                 str(payload.get("code_digest") or run.get("code_digest") or ""),
                 str(run.get("plan_hash") or ""), sampling_manifest_id, contract_id, contract_hash,
                 str(run.get("tool_id") or ""), str(run.get("tool_version") or ""),
                 json.dumps(sensitivity, ensure_ascii=False),
                 json.dumps(metrics, ensure_ascii=False), json.dumps(test_report, ensure_ascii=False), actor),
            ).fetchone()
            pg.commit()
        if row is None:
            row = self.get_validation(workspace_id, validation_id)
        return _row(row) or {}

    def approve_validation(self, workspace_id: str, actor: str, validation_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        require_service_authorization("write")
        validation = self.get_validation(workspace_id, validation_id)
        if validation is None:
            raise ValidationError("validation not found", "validation_not_found")
        if validation.get("status") == "approved":
            return {"validation": validation}
        if validation.get("status") != "awaiting_approval":
            raise ValidationError("validation is not awaiting approval", "validation_not_awaiting_approval")
        with core_connection() as pg:
            set_search_path(pg, "public")
            row = pg.execute(
                "UPDATE bio_validation_records SET status='approved', approved_by=%s, approved_at=now() "
                "WHERE workspace_id=%s AND validation_id=%s AND status='awaiting_approval' RETURNING *",
                (actor, workspace_id, validation_id),
            ).fetchone()
            pg.commit()
        review = BioCaseRegistry().add_review(workspace_id, actor, {
            "subject_type": "validation",
            "subject_id": validation_id,
            "verdict": "supported",
            "next_action": str((payload or {}).get("rationale") or "validation approved"),
        })
        trace = BioCaseRegistry().add_decision_trace(workspace_id, actor, {
            "case_id": validation["case_id"],
            "actor": actor,
            "decision_type": "validation_promoted",
            "subject_id": validation_id,
            "input_refs": [{"code_digest": validation["code_digest"], "plan_hash": validation["plan_hash"],
                            "sampling_manifest_id": validation["sampling_manifest_id"],
                            "contract_id": validation.get("contract_id") or "",
                            "contract_hash": validation.get("contract_hash") or "",
                            "tool_id": validation.get("tool_id") or "",
                            "tool_version": validation.get("tool_version") or "",
                            "sensitivity": validation.get("sensitivity") or []}],
            "output_refs": [{"tier": validation["tier"], "status": "approved"}],
            "rationale": str((payload or {}).get("rationale") or ""),
        })
        return {"validation": _row(row) or {}, "review": review, "decision_trace": trace}
