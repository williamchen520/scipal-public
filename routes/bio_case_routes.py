"""Bio case, report, review, and read-model routes."""
from __future__ import annotations

from contracts.public_error import public_error


def register_routes(bp, context, error, _bio) -> None:
    # route group
    def bio_case_error(exc: _bio.BioCaseError):
        status = 404 if exc.code in {"case_not_found", "task_graph_not_approvable", "report_not_found"} else 409 if exc.code in {"report_signed", "report_not_reviewed"} else 400
        payload, status = public_error({"error": str(exc), "code": exc.code}, status)
        return _bio.jsonify(payload), status

    @bp.post("/api/bio/cases")
    def bio_cases_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().create_case(workspace_id, user_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/cases")
    def bio_cases_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return _bio.jsonify({"cases": _bio.BioCaseRegistry().list_cases(workspace_id)})

    @bp.get("/api/bio/cases/<case_id>")
    def bio_cases_detail(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = _bio.BioCaseRegistry().get_case(workspace_id, case_id)
        if row is None:
            return error("case not found", 404)
        return _bio.jsonify(row)

    @bp.post("/api/bio/cases/<case_id>/task-graphs")
    def bio_task_graphs_create(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = _bio.request.get_json(silent=True) or {}
        payload["case_id"] = case_id
        try:
            row = _bio.BioCaseRegistry().create_task_graph(workspace_id, user_id, payload)
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/task-graphs/<task_graph_id>")
    def bio_task_graphs_detail(task_graph_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = _bio.BioCaseRegistry().get_task_graph(workspace_id, task_graph_id)
        if row is None:
            return error("task graph not found", 404)
        return _bio.jsonify(row)

    @bp.post("/api/bio/task-graphs/<task_graph_id>/approve")
    def bio_task_graphs_approve(task_graph_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().approve_task_graph(workspace_id, user_id, task_graph_id)
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row)

    @bp.post("/api/bio/reports")
    def bio_reports_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().create_report(workspace_id, user_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row), 201

    @bp.post("/api/bio/reviews")
    def bio_reviews_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().add_review(workspace_id, user_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row), 201

    @bp.post("/api/bio/observations")
    def bio_observations_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().add_observation(workspace_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row), 201

    @bp.post("/api/bio/decision-traces")
    def bio_decision_traces_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().add_decision_trace(workspace_id, user_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row), 201


    @bp.post("/api/bio/runs/<run_id>/computed-evidence")
    def bio_computed_evidence(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = _bio.request.get_json(silent=True) or {}
        claim_id = str(payload.get("claim_id") or "").strip()
        if not claim_id:
            return _bio.jsonify({"error": "claim_id is required", "code": "claim_required"}), 400
        run = _bio.get_bio_run(run_id, workspace_id, user_id)
        if run is None:
            return error("run not found", 404)
        try:
            result = _bio.attach_computed_from_run(claim_id, run, payload, actor=user_id)
        except _bio.BioEvidenceError as exc:
            return _bio.jsonify({"error": str(exc), "code": exc.code}), 400
        return _bio.jsonify(result), 201


    def _case_or_404(case_id: str, workspace_id: str):
        return None if _bio.BioCaseRegistry().get_case(workspace_id, case_id) is not None else error("case not found", 404)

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
        return _bio.jsonify({"runs": _bio.BioCaseRegistry().list_runs(workspace_id, case_id)})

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
        return _bio.jsonify({"task_graphs": _bio.BioCaseRegistry().list_task_graphs(workspace_id, case_id)})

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
        return _bio.jsonify({"reports": _bio.BioCaseRegistry().list_reports(workspace_id, case_id)})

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
        return _bio.jsonify({"reviews": _bio.BioCaseRegistry().list_reviews(workspace_id, case_id)})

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
        return _bio.jsonify({"decision_traces": _bio.BioCaseRegistry().list_decision_traces(workspace_id, case_id)})

    @bp.get("/api/bio/runs/<run_id>/observations")
    def bio_run_observations(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        return _bio.jsonify({"observations": _bio.BioCaseRegistry().list_observations(workspace_id, run_id)})

    @bp.get("/api/bio/tool-releases")
    def bio_tool_releases_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return _bio.jsonify({"tool_releases": _bio.ToolReleaseRegistry().list(workspace_id)})


    @bp.get("/api/bio/runs/<run_id>/artifacts")
    def bio_run_artifacts(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        run = _bio.get_bio_run(run_id, workspace_id, user_id)
        if run is None:
            return error("run not found", 404)
        return _bio.jsonify({"artifacts": run.get("artifact_refs") or []})

    @bp.get("/api/bio/runs/<run_id>/reviews")
    def bio_run_reviews(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        return _bio.jsonify({"reviews": _bio.BioCaseRegistry().list_reviews_by_subject(workspace_id, "run", run_id)})

    @bp.post("/api/bio/runs/<run_id>/reviews")
    def bio_run_review_create(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        payload = _bio.request.get_json(silent=True) or {}
        payload["subject_type"] = "run"
        payload["subject_id"] = run_id
        try:
            row = _bio.BioCaseRegistry().add_review(workspace_id, user_id, payload)
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row), 201


    @bp.get("/api/bio/reports/<report_id>")
    def bio_report_detail(report_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = _bio.BioCaseRegistry().get_report(workspace_id, report_id)
        if row is None:
            return error("report not found", 404)
        return _bio.jsonify(row)

    @bp.get("/api/bio/reports/<report_id>/reviews")
    def bio_report_reviews(report_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.BioCaseRegistry().get_report(workspace_id, report_id) is None:
            return error("report not found", 404)
        return _bio.jsonify({"reviews": _bio.BioCaseRegistry().list_reviews_by_subject(workspace_id, "report", report_id)})

    @bp.post("/api/bio/reports/<report_id>/review")
    def bio_report_review(report_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().review_report(workspace_id, user_id, report_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row)

    @bp.post("/api/bio/reports/<report_id>/signoff")
    def bio_report_signoff(report_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().signoff_report(workspace_id, user_id, report_id)
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row)


    @bp.get("/api/bio/code-workspaces/<code_workspace_id>/derivations")
    def code_workspace_derivations(code_workspace_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.CodeWorkspaceRegistry().get_workspace(workspace_id, code_workspace_id) is None:
            return error("code workspace not found", 404)
        return _bio.jsonify({"derivations": _bio.CodeWorkspaceRegistry().list_derivations(workspace_id, code_workspace_id)})


    @bp.get("/api/bio/cases/<case_id>/mode")
    def bio_case_mode(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            return _bio.jsonify(_bio.BioCaseRegistry().get_case_mode(workspace_id, case_id))
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)

    @bp.post("/api/bio/cases/<case_id>/mode")
    def bio_case_mode_set(case_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.BioCaseRegistry().set_case_mode(workspace_id, user_id, case_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioCaseError as exc:
            return bio_case_error(exc)
        return _bio.jsonify(row)


