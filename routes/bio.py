"""Bio tool registration and run admission API."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, request, session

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
        return jsonify({"error": message}), status

    @bp.post("/api/bio/tools")
    def tools_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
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
        payload = request.get_json(silent=True) or {}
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
        return jsonify({"error": str(exc), "code": exc.code}), 400

    @bp.post("/api/bio/sites")
    def sites_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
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
        return jsonify({"error": str(exc), "code": exc.code}), status

    def runner_token() -> str:
        return str(request.headers.get("X-SCIPAL-Runner-Token") or "").strip()

    @bp.post("/api/bio/sites/<site_id>/runner-token")
    def site_runner_token(site_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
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


    def workspace_error(exc: CodeWorkspaceError):
        return jsonify({"error": str(exc), "code": exc.code}), 400

    @bp.post("/api/bio/code-workspaces")
    def code_workspaces_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        try:
            row = CodeWorkspaceRegistry().create_workspace(workspace_id, user_id, payload)
        except CodeWorkspaceError as exc:
            return workspace_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/code-workspaces")
    def code_workspaces_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return jsonify({"code_workspaces": CodeWorkspaceRegistry().list_workspaces(workspace_id)})

    @bp.get("/api/bio/code-workspaces/<code_workspace_id>")
    def code_workspaces_detail(code_workspace_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = CodeWorkspaceRegistry().get_workspace(workspace_id, code_workspace_id)
        if row is None:
            return error("code workspace not found", 404)
        return jsonify(row)

    @bp.post("/api/bio/code-workspaces/<code_workspace_id>/derivations")
    def code_derivations_create(code_workspace_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        try:
            registry = CodeWorkspaceRegistry()
            proposal = payload.get("proposal")
            if isinstance(proposal, dict) and not payload.get("patch"):
                row = registry.create_candidate_from_proposal(
                    workspace_id,
                    user_id,
                    code_workspace_id,
                    proposal,
                    notes=str(payload.get("notes") or ""),
                )
            else:
                row = registry.create_derivation(workspace_id, user_id, code_workspace_id, payload)
        except CodeWorkspaceError as exc:
            return workspace_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/code-derivations/<derivation_id>")
    def code_derivations_detail(derivation_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = CodeWorkspaceRegistry().get_derivation(workspace_id, derivation_id)
        if row is None:
            return error("code derivation not found", 404)
        return jsonify(row)


    def tool_release_error(exc: ToolReleaseError):
        status = 404 if exc.code in {"tool_release_not_found", "derivation_not_found"} else 400
        return jsonify({"error": str(exc), "code": exc.code}), status

    @bp.post("/api/bio/tool-releases")
    def tool_releases_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        approval_id = str(
            payload.get("approval_id") or request.headers.get("X-SCIPAL-Approval-Id") or ""
        )
        if approval_id:
            payload["approval_id"] = approval_id
        try:
            row = ToolReleaseRegistry().create_from_derivation(workspace_id, user_id, payload)
        except (ToolReleaseError, ValueError) as exc:
            return tool_release_error(exc) if isinstance(exc, ToolReleaseError) else error(str(exc))
        return jsonify(row), 201

    @bp.post("/api/bio/approvals")
    def approvals_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        try:
            record = ApprovalRegistry().create(
                workspace_id,
                user_id,
                str(payload.get("action") or ""),
                target_type=str(payload.get("target_type") or ""),
                target_id=str(payload.get("target_id") or ""),
                target_digest=str(payload.get("target_digest") or ""),
                scope=str(payload.get("scope") or ""),
                ttl_seconds=int(payload.get("ttl_seconds") or 86400),
                single_use=bool(payload.get("single_use", True)),
            )
        except (ApprovalError, ValueError, TypeError) as exc:
            return jsonify({
                "error": str(exc),
                "code": getattr(exc, "code", "invalid_request"),
            }), 400
        return jsonify(record.as_dict()), 201

    @bp.post("/api/bio/approvals/<approval_id>/revoke")
    def approvals_revoke(approval_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        require_human_action()
        payload = request.get_json(silent=True) or {}
        try:
            record = ApprovalRegistry().revoke(
                approval_id, user_id, str(payload.get("reason") or ""),
                workspace_id=workspace_id,
            )
        except ApprovalError as exc:
            status = 404 if exc.code == "approval_not_found" else (
                409 if exc.code in {
                    "approval_not_active", "approval_signature_invalid",
                    "approval_workspace_mismatch",
                } else 400
            )
            return jsonify({"error": str(exc), "code": exc.code}), status
        return jsonify(record.as_dict())

    @bp.post("/api/bio/tool-releases/<tool_id>/<version>/approve")
    def tool_releases_approve(tool_id: str, version: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        approval_id = str(
            payload.get("approval_id") or request.headers.get("X-SCIPAL-Approval-Id") or ""
        )
        approval_scope = str(payload.get("approval_scope") or "")
        try:
            row = ToolReleaseRegistry().approve(
                workspace_id, user_id, tool_id, version,
                approval_id=approval_id, approval_scope=approval_scope,
            )
        except ToolReleaseError as exc:
            return tool_release_error(exc)
        return jsonify(row)

    @bp.get("/api/bio/tool-releases/<tool_id>/<version>")
    def tool_releases_detail(tool_id: str, version: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = ToolReleaseRegistry().get(workspace_id, tool_id, version)
        if row is None:
            return error("tool release not found", 404)
        return jsonify(row)


    def bio_case_error(exc: BioCaseError):
        status = 404 if exc.code in {"case_not_found", "task_graph_not_approvable", "report_not_found"} else 409 if exc.code in {"report_signed", "report_not_reviewed"} else 400
        return jsonify({"error": str(exc), "code": exc.code}), status

    @bp.post("/api/bio/cases")
    def bio_cases_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().create_case(workspace_id, user_id, request.get_json(silent=True) or {})
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/cases")
    def bio_cases_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return jsonify({"cases": BioCaseRegistry().list_cases(workspace_id)})

    @bp.get("/api/bio/cases/<case_id>")
    def bio_cases_detail(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = BioCaseRegistry().get_case(workspace_id, case_id)
        if row is None:
            return error("case not found", 404)
        return jsonify(row)

    @bp.post("/api/bio/cases/<case_id>/task-graphs")
    def bio_task_graphs_create(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        payload["case_id"] = case_id
        try:
            row = BioCaseRegistry().create_task_graph(workspace_id, user_id, payload)
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/task-graphs/<task_graph_id>")
    def bio_task_graphs_detail(task_graph_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = BioCaseRegistry().get_task_graph(workspace_id, task_graph_id)
        if row is None:
            return error("task graph not found", 404)
        return jsonify(row)

    @bp.post("/api/bio/task-graphs/<task_graph_id>/approve")
    def bio_task_graphs_approve(task_graph_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().approve_task_graph(workspace_id, user_id, task_graph_id)
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row)

    @bp.post("/api/bio/reports")
    def bio_reports_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().create_report(workspace_id, user_id, request.get_json(silent=True) or {})
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row), 201

    @bp.post("/api/bio/reviews")
    def bio_reviews_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().add_review(workspace_id, user_id, request.get_json(silent=True) or {})
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row), 201

    @bp.post("/api/bio/observations")
    def bio_observations_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().add_observation(workspace_id, request.get_json(silent=True) or {})
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row), 201

    @bp.post("/api/bio/decision-traces")
    def bio_decision_traces_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().add_decision_trace(workspace_id, user_id, request.get_json(silent=True) or {})
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row), 201


    @bp.post("/api/bio/runs/<run_id>/computed-evidence")
    def bio_computed_evidence(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        claim_id = str(payload.get("claim_id") or "").strip()
        if not claim_id:
            return jsonify({"error": "claim_id is required", "code": "claim_required"}), 400
        run = get_bio_run(run_id, workspace_id, user_id)
        if run is None:
            return error("run not found", 404)
        try:
            result = attach_computed_from_run(claim_id, run, payload, actor=user_id)
        except BioEvidenceError as exc:
            return jsonify({"error": str(exc), "code": exc.code}), 400
        return jsonify(result), 201


    def _case_or_404(case_id: str, workspace_id: str):
        return None if BioCaseRegistry().get_case(workspace_id, case_id) is not None else error("case not found", 404)

    @bp.get("/api/bio/cases/<case_id>/runs")
    def bio_case_runs(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        missing = _case_or_404(case_id, workspace_id)
        if missing:
            return missing
        return jsonify({"runs": BioCaseRegistry().list_runs(workspace_id, case_id)})

    @bp.get("/api/bio/cases/<case_id>/task-graphs")
    def bio_case_task_graphs(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        missing = _case_or_404(case_id, workspace_id)
        if missing:
            return missing
        return jsonify({"task_graphs": BioCaseRegistry().list_task_graphs(workspace_id, case_id)})

    @bp.get("/api/bio/cases/<case_id>/reports")
    def bio_case_reports(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        missing = _case_or_404(case_id, workspace_id)
        if missing:
            return missing
        return jsonify({"reports": BioCaseRegistry().list_reports(workspace_id, case_id)})

    @bp.get("/api/bio/cases/<case_id>/reviews")
    def bio_case_reviews(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        missing = _case_or_404(case_id, workspace_id)
        if missing:
            return missing
        return jsonify({"reviews": BioCaseRegistry().list_reviews(workspace_id, case_id)})

    @bp.get("/api/bio/cases/<case_id>/decision-traces")
    def bio_case_decision_traces(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        missing = _case_or_404(case_id, workspace_id)
        if missing:
            return missing
        return jsonify({"decision_traces": BioCaseRegistry().list_decision_traces(workspace_id, case_id)})

    @bp.get("/api/bio/runs/<run_id>/observations")
    def bio_run_observations(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        return jsonify({"observations": BioCaseRegistry().list_observations(workspace_id, run_id)})

    @bp.get("/api/bio/tool-releases")
    def bio_tool_releases_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return jsonify({"tool_releases": ToolReleaseRegistry().list(workspace_id)})


    @bp.get("/api/bio/runs/<run_id>/artifacts")
    def bio_run_artifacts(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        run = get_bio_run(run_id, workspace_id, user_id)
        if run is None:
            return error("run not found", 404)
        return jsonify({"artifacts": run.get("artifact_refs") or []})

    @bp.get("/api/bio/runs/<run_id>/reviews")
    def bio_run_reviews(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        return jsonify({"reviews": BioCaseRegistry().list_reviews_by_subject(workspace_id, "run", run_id)})

    @bp.post("/api/bio/runs/<run_id>/reviews")
    def bio_run_review_create(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        payload = request.get_json(silent=True) or {}
        payload["subject_type"] = "run"
        payload["subject_id"] = run_id
        try:
            row = BioCaseRegistry().add_review(workspace_id, user_id, payload)
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row), 201


    @bp.get("/api/bio/reports/<report_id>")
    def bio_report_detail(report_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = BioCaseRegistry().get_report(workspace_id, report_id)
        if row is None:
            return error("report not found", 404)
        return jsonify(row)

    @bp.get("/api/bio/reports/<report_id>/reviews")
    def bio_report_reviews(report_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if BioCaseRegistry().get_report(workspace_id, report_id) is None:
            return error("report not found", 404)
        return jsonify({"reviews": BioCaseRegistry().list_reviews_by_subject(workspace_id, "report", report_id)})

    @bp.post("/api/bio/reports/<report_id>/review")
    def bio_report_review(report_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().review_report(workspace_id, user_id, report_id, request.get_json(silent=True) or {})
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row)

    @bp.post("/api/bio/reports/<report_id>/signoff")
    def bio_report_signoff(report_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().signoff_report(workspace_id, user_id, report_id)
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row)


    @bp.get("/api/bio/code-workspaces/<code_workspace_id>/derivations")
    def code_workspace_derivations(code_workspace_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if CodeWorkspaceRegistry().get_workspace(workspace_id, code_workspace_id) is None:
            return error("code workspace not found", 404)
        return jsonify({"derivations": CodeWorkspaceRegistry().list_derivations(workspace_id, code_workspace_id)})


    @bp.get("/api/bio/cases/<case_id>/mode")
    def bio_case_mode(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            return jsonify(BioCaseRegistry().get_case_mode(workspace_id, case_id))
        except BioCaseError as exc:
            return bio_case_error(exc)

    @bp.post("/api/bio/cases/<case_id>/mode")
    def bio_case_mode_set(case_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = BioCaseRegistry().set_case_mode(workspace_id, user_id, case_id, request.get_json(silent=True) or {})
        except BioCaseError as exc:
            return bio_case_error(exc)
        return jsonify(row)


    def bio_step_error(exc: BioStepError):
        status = 404 if exc.code in {"run_not_found", "step_not_found", "checkpoint_not_found"} else 409 if exc.code in {
            "step_gate_required", "step_gate_not_required", "step_not_awaiting_review", "step_not_pending"
        } else 400
        return jsonify({"error": str(exc), "code": exc.code}), status

    @bp.get("/api/bio/runs/<run_id>/steps")
    def bio_run_steps_list(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        return jsonify({"steps": BioStepRegistry().list_steps(workspace_id, run_id)})

    @bp.post("/api/bio/runs/<run_id>/steps")
    def bio_run_steps_initialize(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        payload = request.get_json(silent=True) or {}
        try:
            rows = BioStepRegistry().initialize_steps(workspace_id, run_id, payload.get("contract") or {})
        except BioStepError as exc:
            return bio_step_error(exc)
        return jsonify({"steps": rows}), 201

    @bp.post("/api/bio/runs/<run_id>/steps/<step_id>/approve")
    def bio_run_step_approve(run_id: str, step_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        try:
            row = BioStepRegistry().approve_step(workspace_id, user_id, run_id, step_id, request.get_json(silent=True) or {})
        except BioStepError as exc:
            return bio_step_error(exc)
        return jsonify(row)

    @bp.get("/api/bio/runs/<run_id>/checkpoints")
    def bio_run_checkpoints_list(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        return jsonify({"checkpoints": BioStepRegistry().list_checkpoints(workspace_id, run_id)})

    @bp.post("/api/bio/runs/<run_id>/branches")
    def bio_run_branch_create(run_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        try:
            row = BioStepRegistry().create_branch(workspace_id, user_id, run_id, request.get_json(silent=True) or {})
        except BioStepError as exc:
            return bio_step_error(exc)
        return jsonify(row), 201


    def bio_validation_error(exc: Exception):
        code = getattr(exc, "code", "validation_error")
        status = 404 if code in {
            "case_not_found", "data_asset_not_found", "sampling_plan_not_found", "sampling_manifest_not_found",
            "run_not_found", "validation_not_found",
        } else 409 if code in {"validation_not_awaiting_approval"} else 400
        return jsonify({"error": str(exc), "code": code}), status

    @bp.post("/api/bio/cases/<case_id>/sampling-plans")
    def bio_sampling_plan_create(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        payload = request.get_json(silent=True) or {}
        payload["case_id"] = case_id
        try:
            row = SamplingRegistry().create_plan(workspace_id, user_id, payload)
        except SamplingError as exc:
            return bio_validation_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/cases/<case_id>/sampling-plans")
    def bio_sampling_plans_list(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        return jsonify({"sampling_plans": SamplingRegistry().list_plans(workspace_id, case_id)})

    @bp.post("/api/bio/cases/<case_id>/sampling-manifests")
    def bio_sampling_manifest_create(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        try:
            row = SamplingRegistry().create_manifest(workspace_id, user_id, request.get_json(silent=True) or {})
        except SamplingError as exc:
            return bio_validation_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/cases/<case_id>/sampling-manifests")
    def bio_sampling_manifests_list(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        return jsonify({"sampling_manifests": SamplingRegistry().list_manifests(workspace_id, case_id)})

    @bp.post("/api/bio/runs/<run_id>/validation-records")
    def bio_validation_create(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        payload = request.get_json(silent=True) or {}
        payload["run_id"] = run_id
        try:
            row = ValidationRegistry().create_validation(workspace_id, user_id, payload)
        except ValidationError as exc:
            return bio_validation_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/cases/<case_id>/validation-records")
    def bio_validation_list(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        return jsonify({"validation_records": ValidationRegistry().list_validations(workspace_id, case_id)})

    @bp.post("/api/bio/validations/<validation_id>/approve")
    def bio_validation_approve(validation_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = ValidationRegistry().approve_validation(workspace_id, user_id, validation_id, request.get_json(silent=True) or {})
        except ValidationError as exc:
            return bio_validation_error(exc)
        return jsonify(row)


    def tool_contract_error(exc: ToolContractError):
        status = 404 if exc.code == "contract_not_found" else 409 if exc.code in {
            "invalid_contract_status", "contract_not_in_review"
        } else 400
        return jsonify({"error": str(exc), "code": exc.code}), status

    @bp.post("/api/bio/tool-contracts")
    def tool_contract_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = ToolContractRegistry().create(workspace_id, user_id, request.get_json(silent=True) or {})
        except ToolContractError as exc:
            return tool_contract_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/tool-contracts")
    def tool_contract_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        rows = ToolContractRegistry().list(
            workspace_id,
            tool_id=str(request.args.get("tool_id") or ""),
            status=str(request.args.get("status") or ""),
        )
        return jsonify({"contracts": rows})

    @bp.get("/api/bio/tool-contracts/<contract_id>")
    def tool_contract_detail(contract_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = ToolContractRegistry().get(workspace_id, contract_id)
        if row is None:
            return error("contract not found", 404)
        return jsonify(row)

    @bp.post("/api/bio/tool-contracts/<contract_id>/submit")
    def tool_contract_submit(contract_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = ToolContractRegistry().submit(workspace_id, user_id, contract_id)
        except ToolContractError as exc:
            return tool_contract_error(exc)
        return jsonify(row)

    @bp.post("/api/bio/tool-contracts/<contract_id>/approve")
    def tool_contract_approve(contract_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        try:
            row = ToolContractRegistry().approve(workspace_id, user_id, contract_id, str(payload.get("rationale") or ""))
        except ToolContractError as exc:
            return tool_contract_error(exc)
        return jsonify(row)

    @bp.post("/api/bio/tool-contracts/<contract_id>/deprecate")
    def tool_contract_deprecate(contract_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = ToolContractRegistry().deprecate(workspace_id, user_id, contract_id)
        except ToolContractError as exc:
            return tool_contract_error(exc)
        return jsonify(row)


    @bp.post("/api/bio/tool-contracts/inspect")
    def tool_contract_inspect():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            draft = ToolInspector().inspect(request.get_json(silent=True) or {})
        except ToolInspectorError as exc:
            return jsonify({"error": str(exc), "code": exc.code}), 400
        episode = None
        persistence = {"status": "recorded"}
        try:
            episode = ToolInspectionMemoryStore().record_episode(workspace_id, user_id, draft)
        except InspectionMemoryError as exc:
            if exc.code != "invalid_episode":
                return jsonify({"error": str(exc), "code": exc.code}), 400
            persistence = {"status": "skipped", "reason": str(exc)}
        return jsonify({
            "draft": draft,
            "episode": episode,
            "memory_persistence": persistence,
            "status": "inspection_draft_requires_human_review",
        }), 200

    def tool_inspection_error(exc: InspectionMemoryError):
        if exc.code in {"episode_not_found", "skill_not_found"}:
            return jsonify({"error": str(exc), "code": exc.code}), 404
        if exc.code in {"invalid_skill_status", "invalid_episode_status"}:
            return jsonify({"error": str(exc), "code": exc.code}), 409
        return jsonify({"error": str(exc), "code": exc.code}), 400

    @bp.get("/api/bio/tool-inspections/episodes")
    def tool_inspection_episodes():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            episodes = ToolInspectionMemoryStore().list_episodes(
                workspace_id,
                tool_id=str(request.args.get("tool_id") or "").strip(),
                status=str(request.args.get("status") or "").strip(),
            )
        except InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        return jsonify({"episodes": episodes})

    @bp.get("/api/bio/tool-inspections/episodes/<episode_id>")
    def tool_inspection_episode_detail(episode_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            episode = ToolInspectionMemoryStore().get_episode(workspace_id, episode_id)
        except InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        if episode is None:
            return jsonify({"error": "episode not found", "code": "episode_not_found"}), 404
        return jsonify({"episode": episode})

    @bp.post("/api/bio/tool-inspections/episodes/<episode_id>/feedback")
    def tool_inspection_episode_feedback(episode_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        try:
            episode = ToolInspectionMemoryStore().record_feedback(
                workspace_id, user_id, episode_id,
                outcome=str(payload.get("outcome") or ""),
                cause=str(payload.get("cause") or ""),
                detail=str(payload.get("detail") or ""),
                evidence_refs=payload.get("evidence_refs") or [],
            )
        except InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        verdict = "supported" if episode.get("status") == "reviewed" else "refuted"
        review = BioCaseRegistry().add_review(workspace_id, user_id, {
            "subject_type": "tool_inspection_episode",
            "subject_id": episode_id,
            "verdict": verdict,
            "evidence_refs": payload.get("evidence_refs") or [],
            "next_action": str(payload.get("detail") or payload.get("cause") or ""),
        })
        return jsonify({"episode": episode, "review": review})

    @bp.get("/api/bio/tool-inspections/skills")
    def tool_inspection_skills():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            skills = ToolInspectionMemoryStore().list_skills(
                workspace_id,
                tool_id=str(request.args.get("tool_id") or "").strip(),
                status=str(request.args.get("status") or "").strip(),
            )
        except InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        return jsonify({"skills": skills})

    @bp.post("/api/bio/tool-inspections/skills")
    def tool_inspection_skill_propose():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            skill = ToolInspectionMemoryStore().propose_skill(
                workspace_id, user_id, request.get_json(silent=True) or {},
            )
        except InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        return jsonify({"skill": skill}), 201

    @bp.post("/api/bio/tool-inspections/skills/<skill_id>/<int:version>/review")
    def tool_inspection_skill_review(skill_id: str, version: int):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        try:
            skill = ToolInspectionMemoryStore().review_skill(
                workspace_id, user_id, skill_id, version,
                decision=str(payload.get("decision") or ""),
                reason=str(payload.get("reason") or ""),
            )
        except InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        verdict = "supported" if skill.get("status") == "approved" else "refuted"
        review = BioCaseRegistry().add_review(workspace_id, user_id, {
            "subject_type": "tool_inspection_skill",
            "subject_id": f"{skill_id}@{version}",
            "verdict": verdict,
            "next_action": str(payload.get("reason") or ""),
        })
        return jsonify({"skill": skill, "review": review})


    def incident_error(exc: IncidentError):
        status = 404 if exc.code in {"incident_not_found", "repair_not_found", "rerun_not_found"} else 409 if exc.code in {
            "incident_closed", "repair_not_proposed", "repair_not_approved", "rerun_not_completed", "closure_evidence_required"
        } else 400
        return jsonify({"error": str(exc), "code": exc.code}), status

    @bp.post("/api/bio/incidents")
    def bio_incident_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = IncidentRegistry().report(workspace_id, user_id, request.get_json(silent=True) or {})
        except IncidentError as exc:
            return incident_error(exc)
        return jsonify(row), 201

    @bp.get("/api/bio/incidents")
    def bio_incident_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        status = str(request.args.get("status") or "").strip()
        return jsonify({"incidents": IncidentRegistry().list_incidents(workspace_id, status=status)})

    @bp.get("/api/bio/incidents/<incident_id>")
    def bio_incident_detail(incident_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = IncidentRegistry().get_incident(workspace_id, incident_id)
        if row is None:
            return error("incident not found", 404)
        return jsonify(row)

    @bp.get("/api/bio/incidents/<incident_id>/repairs")
    def bio_incident_repairs(incident_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if IncidentRegistry().get_incident(workspace_id, incident_id) is None:
            return error("incident not found", 404)
        return jsonify({"repairs": IncidentRegistry().list_repairs(workspace_id, incident_id)})

    @bp.post("/api/bio/incidents/<incident_id>/repairs")
    def bio_repair_create(incident_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = IncidentRegistry().add_repair(workspace_id, user_id, incident_id, request.get_json(silent=True) or {})
        except IncidentError as exc:
            return incident_error(exc)
        return jsonify(row), 201

    @bp.post("/api/bio/repairs/<repair_id>/approve")
    def bio_repair_approve(repair_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = IncidentRegistry().approve_repair(workspace_id, user_id, repair_id, request.get_json(silent=True) or {})
        except IncidentError as exc:
            return incident_error(exc)
        return jsonify(row)

    @bp.post("/api/bio/incidents/<incident_id>/close")
    def bio_incident_close(incident_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = IncidentRegistry().close_incident(workspace_id, user_id, incident_id, request.get_json(silent=True) or {})
        except IncidentError as exc:
            return incident_error(exc)
        return jsonify(row)


    @bp.post("/api/bio/incidents/<incident_id>/resume")
    def bio_incident_resume(incident_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = IncidentRegistry().resume_incident(workspace_id, user_id, incident_id, request.get_json(silent=True) or {})
        except IncidentError as exc:
            return incident_error(exc)
        return jsonify(row), 201


    @bp.get("/api/bio/platform/readiness")
    def bio_platform_readiness():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return jsonify(platform_readiness(workspace_id))


    @bp.post("/api/bio/tool-contracts/<contract_id>/retire")
    def tool_contract_retire(contract_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = ToolContractRegistry().retire(workspace_id, user_id, contract_id)
        except ToolContractError as exc:
            return tool_contract_error(exc)
        return jsonify(row)

    @bp.post("/api/bio/tool-releases/<tool_id>/<version>/retire")
    def tool_releases_retire(tool_id: str, version: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = request.get_json(silent=True) or {}
        approval_id = str(
            payload.get("approval_id") or request.headers.get("X-SCIPAL-Approval-Id") or ""
        )
        approval_scope = str(payload.get("approval_scope") or "")
        try:
            row = ToolReleaseRegistry().retire(
                workspace_id, user_id, tool_id, version,
                approval_id=approval_id, approval_scope=approval_scope,
            )
        except ToolReleaseError as exc:
            return jsonify({"error": str(exc), "code": exc.code}), 404 if exc.code == "tool_release_not_found" else 409
        return jsonify(row)


    @bp.get("/api/bio/platform/audit-report")
    def bio_platform_audit_report():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            limit = int(request.args.get("limit") or 10)
        except ValueError:
            limit = 10
        return jsonify(platform_audit_report(workspace_id, limit=limit))


    @bp.post("/api/bio/platform/refresh-providers")
    def bio_platform_refresh_providers():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return jsonify({"providers": refresh_provider_health()})


    return bp
