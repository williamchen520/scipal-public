"""Bio tool registration and run admission API."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, request, session

from contracts.public_error import public_error
from services.experiments.bio_runs import (
    BioRunError,
    create_bio_run,
    get_bio_run,
    list_tools,
    register_tool,
)
from services.security.principal import current
from services.tenancy.web import resolve_workspace
from services.runtime.execution_sites import SiteRegistry, SiteRegistryError
from services.runtime.execution_api_contract import ExecutionApiError, validate_response
from services.runtime.external_execution import adapt_execution_request
from services.runtime.site_jobs import SiteJobError, SiteJobRegistry
from services.runtime.operations import OperationError, OperationRegistry
from services.runtime.code_workspaces import CodeWorkspaceError, CodeWorkspaceRegistry
from services.runtime.tool_releases import ToolReleaseError, ToolReleaseRegistry
from services.runtime.bio_cases import BioCaseError, BioCaseRegistry
from services.runtime.bio_evidence import BioEvidenceError, attach_computed_from_run
from services.runtime.bio_steps import BioStepError, BioStepRegistry
from services.runtime.bio_sampling import SamplingError, SamplingRegistry
from services.runtime.bio_validation import ValidationError, ValidationRegistry
from services.runtime.bio_incidents import IncidentError, IncidentRegistry
from services.runtime.tool_contracts import ToolContractError, ToolContractRegistry
from services.runtime.tool_inspector import ToolInspector, ToolInspectorError
from services.runtime.tool_inspection_memory import InspectionMemoryError, ToolInspectionMemoryStore
from services.runtime.platform_readiness import platform_readiness
from services.runtime.platform_audit_report import platform_audit_report
from services.runtime.provider_health import refresh_provider_health
from services.security.human_action import require_human_action
from services.security.enforcement import require_service_authorization
from services.governance.approvals import ApprovalError, ApprovalRegistry


def build_bio_blueprint(*, db_path: str | Path, log: Any = None) -> Blueprint:
    bp = Blueprint("bio", __name__)
    db = str(db_path)

    def context() -> tuple[str | None, str | None]:
        principal = current()
        user_id = session.get("user_id") or (principal.user_id if principal is not None else None)
        if not user_id:
            return None, None
        return user_id, resolve_workspace(db_path=db)

    def error(message: str, status: int = 400):
        payload, code = public_error({"error": message}, status)
        return jsonify(payload), code

    def require_workspace_manager():
        """Require an owner-level workspace action for runner-token issuance."""
        try:
            require_service_authorization("manage_workspace")
        except PermissionError:
            return error("workspace management permission required", 403)
        return None

    @bp.post("/api/bio/tools")
    def tools_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        try:
            row = register_tool(workspace_id, user_id, payload)
        except (BioRunError, ValueError) as exc:
            return error(str(exc))
        return jsonify(row), 201

    @bp.get("/api/bio/tools")
    def tools_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            rows = list_tools(workspace_id, str(request.args.get("status") or ""))
        except ValueError as exc:
            return error(str(exc))
        return jsonify({"tools": rows})

    @bp.post("/api/bio/runs")
    def runs_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        if payload.get("api_version"):
            try:
                adapted = adapt_execution_request(payload, workspace_id=workspace_id)
                row = create_bio_run(workspace_id, user_id, adapted["bio_run_payload"])
            except (ExecutionApiError, BioRunError, ValueError) as exc:
                status = 403 if getattr(exc, "code", "") == "workspace_mismatch" else 400
                body = {"error": str(exc)}
                code = getattr(exc, "code", "")
                if code:
                    body["code"] = code
                payload, status = public_error(body, status)
                return jsonify(payload), status
            response = {
                "api_version": adapted["api_version"],
                "run_id": str(row.get("run_id") or ""),
                "external_run_id": adapted["external_run_id"],
                "correlation_id": str(
                    adapted["bio_run_payload"].get("correlation_id") or ""
                ),
                "trace_id": adapted["trace_id"],
                "status": str(row.get("status") or "queued"),
                "receipt": row,
            }
            try:
                response = validate_response(response)
            except ExecutionApiError as exc:
                return jsonify({
                    "error": "execution response contract violation",
                    "code": exc.code,
                }), 500
            return jsonify(response), 201
        try:
            row = create_bio_run(workspace_id, user_id, payload)
        except (BioRunError, ValueError) as exc:
            return error(str(exc))
        return jsonify(row), 201

    @bp.get("/api/bio/runs/<run_id>")
    def runs_detail(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = get_bio_run(run_id, workspace_id, user_id)
        if row is None:
            return error("run not found", 404)
        return jsonify(row)

    def site_error(exc: SiteRegistryError):
        payload, status = public_error({"error": str(exc), "code": exc.code}, 400)
        return jsonify(payload), status

    @bp.post("/api/bio/sites")
    def sites_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        try:
            row = SiteRegistry().register_site(workspace_id, user_id, payload)
        except (SiteRegistryError, ValueError) as exc:
            return site_error(exc) if isinstance(exc, SiteRegistryError) else error(str(exc))
        return jsonify(row), 201

    @bp.get("/api/bio/sites")
    def sites_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            rows = SiteRegistry().list_sites(workspace_id, str(request.args.get("kind") or ""))
        except ValueError as exc:
            return error(str(exc))
        return jsonify({"sites": rows})

    @bp.get("/api/bio/sites/<site_id>")
    def sites_detail(site_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = SiteRegistry().get_site(workspace_id, site_id)
        if row is None:
            return error("site not found", 404)
        return jsonify(row)

    @bp.post("/api/bio/data-assets")
    def data_assets_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        try:
            row = SiteRegistry().register_data_asset(workspace_id, user_id, payload)
        except (SiteRegistryError, ValueError) as exc:
            return site_error(exc) if isinstance(exc, SiteRegistryError) else error(str(exc))
        return jsonify(row), 201

    @bp.get("/api/bio/data-assets")
    def data_assets_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            rows = SiteRegistry().list_data_assets(
                workspace_id, str(request.args.get("site_id") or "")
            )
        except ValueError as exc:
            return error(str(exc))
        return jsonify({"data_assets": rows})

    @bp.post("/api/bio/schedule")
    def schedule():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        try:
            result = SiteRegistry().schedule(workspace_id, payload)
        except SiteRegistryError as exc:
            return site_error(exc)
        except ValueError as exc:
            return error(str(exc))
        return jsonify({"ok": True, **result})


    def site_job_error(exc: SiteJobError):
        status = 401 if exc.code == "invalid_site_token" else 404 if exc.code == "job_not_found" else 400
        payload, status = public_error({"error": str(exc), "code": exc.code}, status)
        return jsonify(payload), status

    def runner_token() -> str:
        return str(request.headers.get("X-SCIPAL-Runner-Token") or "").strip()

    @bp.post("/api/bio/sites/<site_id>/runner-token")
    def site_runner_token(site_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        denied = require_workspace_manager()
        if denied is not None:
            return denied
        if SiteRegistry().get_site(workspace_id, site_id) is None:
            return error("site not found", 404)
        try:
            row = SiteJobRegistry().issue_token(workspace_id, site_id, user_id)
        except SiteJobError as exc:
            return site_job_error(exc)
        return jsonify(row), 201

    @bp.post("/api/bio/site-jobs")
    def site_jobs_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        try:
            row = SiteJobRegistry(operations=OperationRegistry()).enqueue(workspace_id, user_id, payload)
        except SiteJobError as exc:
            return site_job_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/site-jobs/<job_id>")
    def site_jobs_detail(job_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = SiteJobRegistry().get(workspace_id, job_id)
        if row is None:
            return error("site job not found", 404)
        return jsonify(row)

    @bp.post("/api/bio/site-jobs/claim")
    def site_jobs_claim():
        try:
            row = SiteJobRegistry().claim(runner_token())
        except SiteJobError as exc:
            return site_job_error(exc)
        return jsonify({"job": row})

    @bp.post("/api/bio/site-jobs/<job_id>/complete")
    def site_jobs_complete(job_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            row = SiteJobRegistry().complete(runner_token(), job_id, payload.get("result") or {})
        except SiteJobError as exc:
            return site_job_error(exc)
        return jsonify({"job": row})

    @bp.get("/api/bio/operations")
    def operations_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            limit = int(request.args.get("limit") or 100)
        except (TypeError, ValueError):
            return error("limit must be an integer", 400)
        try:
            rows = OperationRegistry().list(
                workspace_id,
                status=str(request.args.get("status") or ""),
                task_id=str(request.args.get("task_id") or ""),
                limit=limit,
            )
        except OperationError as exc:
            return error(str(exc), 400)
        return jsonify({"operations": rows})

    @bp.get("/api/bio/operations/<operation_id>")
    def operation_detail(operation_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            detail = OperationRegistry().get_detail(workspace_id, operation_id)
        except OperationError as exc:
            return error(str(exc), 400)
        if detail is None:
            return error("operation not found", 404)
        return jsonify(detail)

    @bp.post("/api/bio/operations/<operation_id>/retry")
    def operation_retry(operation_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        try:
            row = OperationRegistry().retry(workspace_id, operation_id)
        except OperationError as exc:
            status = 404 if exc.code == "operation_not_found" else 409 if exc.code == "retry_not_allowed" else 400
            return error(str(exc), status)
        if row is None:
            return error("operation not found", 404)
        return jsonify({"operation": row})

    @bp.post("/api/bio/operations/<operation_id>/cancel")
    def operation_cancel(operation_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        try:
            row = OperationRegistry().cancel(workspace_id, operation_id)
        except OperationError as exc:
            status = 404 if exc.code == "operation_not_found" else 409 if exc.code == "cancel_not_possible" else 400
            return error(str(exc), status)
        if row is None:
            return error("operation not found", 404)
        return jsonify({"operation": row})


    from routes.bio_code_routes import register_routes as register_bio_code_routes
    from routes.bio_case_routes import register_routes as register_bio_case_routes
    from routes.bio_step_routes import register_routes as register_bio_step_routes
    from routes.bio_governance_routes import register_routes as register_bio_governance_routes

    deps = sys.modules[__name__]
    register_bio_code_routes(bp, context, error, deps)
    register_bio_case_routes(bp, context, error, deps)
    register_bio_step_routes(bp, context, error, deps)
    register_bio_governance_routes(bp, context, error, deps)

    return bp
