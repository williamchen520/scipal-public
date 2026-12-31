"""Bio step, checkpoint, validation, and sampling routes."""
from __future__ import annotations

from contracts.public_error import public_error


def register_routes(bp, context, error, _bio) -> None:
    # route group
    def bio_step_error(exc: _bio.BioStepError):
        status = 404 if exc.code in {"run_not_found", "step_not_found", "checkpoint_not_found"} else 409 if exc.code in {
            "step_gate_required", "step_gate_not_required", "step_not_awaiting_review", "step_not_pending"
        } else 400
        payload, status = public_error({"error": str(exc), "code": exc.code}, status)
        return _bio.jsonify(payload), status

    @bp.get("/api/bio/runs/<run_id>/steps")
    def bio_run_steps_list(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        return _bio.jsonify({"steps": _bio.BioStepRegistry().list_steps(workspace_id, run_id)})

    @bp.post("/api/bio/runs/<run_id>/steps")
    def bio_run_steps_initialize(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        payload = _bio.request.get_json(silent=True) or {}
        try:
            rows = _bio.BioStepRegistry().initialize_steps(workspace_id, run_id, payload.get("contract") or {})
        except _bio.BioStepError as exc:
            return bio_step_error(exc)
        return _bio.jsonify({"steps": rows}), 201

    @bp.post("/api/bio/runs/<run_id>/steps/<step_id>/approve")
    def bio_run_step_approve(run_id: str, step_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        try:
            row = _bio.BioStepRegistry().approve_step(workspace_id, user_id, run_id, step_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioStepError as exc:
            return bio_step_error(exc)
        return _bio.jsonify(row)

    @bp.get("/api/bio/runs/<run_id>/checkpoints")
    def bio_run_checkpoints_list(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        return _bio.jsonify({"checkpoints": _bio.BioStepRegistry().list_checkpoints(workspace_id, run_id)})

    @bp.post("/api/bio/runs/<run_id>/branches")
    def bio_run_branch_create(run_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        try:
            row = _bio.BioStepRegistry().create_branch(workspace_id, user_id, run_id, _bio.request.get_json(silent=True) or {})
        except _bio.BioStepError as exc:
            return bio_step_error(exc)
        return _bio.jsonify(row), 201


    def bio_validation_error(exc: Exception):
        code = getattr(exc, "code", "validation_error")
        status = 404 if code in {
            "case_not_found", "data_asset_not_found", "sampling_plan_not_found", "sampling_manifest_not_found",
            "run_not_found", "validation_not_found",
        } else 409 if code in {"validation_not_awaiting_approval"} else 400
        payload, status = public_error({"error": str(exc), "code": code}, status)
        return _bio.jsonify(payload), status

    @bp.post("/api/bio/cases/<case_id>/sampling-plans")
    def bio_sampling_plan_create(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        payload = _bio.request.get_json(silent=True) or {}
        payload["case_id"] = case_id
        try:
            row = _bio.SamplingRegistry().create_plan(workspace_id, user_id, payload)
        except _bio.SamplingError as exc:
            return bio_validation_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/cases/<case_id>/sampling-plans")
    def bio_sampling_plans_list(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        return _bio.jsonify({"sampling_plans": _bio.SamplingRegistry().list_plans(workspace_id, case_id)})

    @bp.post("/api/bio/cases/<case_id>/sampling-manifests")
    def bio_sampling_manifest_create(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        try:
            row = _bio.SamplingRegistry().create_manifest(workspace_id, user_id, _bio.request.get_json(silent=True) or {})
        except _bio.SamplingError as exc:
            return bio_validation_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/cases/<case_id>/sampling-manifests")
    def bio_sampling_manifests_list(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        return _bio.jsonify({"sampling_manifests": _bio.SamplingRegistry().list_manifests(workspace_id, case_id)})

    @bp.post("/api/bio/runs/<run_id>/validation-records")
    def bio_validation_create(run_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.get_bio_run(run_id, workspace_id, user_id) is None:
            return error("run not found", 404)
        payload = _bio.request.get_json(silent=True) or {}
        payload["run_id"] = run_id
        try:
            row = _bio.ValidationRegistry().create_validation(workspace_id, user_id, payload)
        except _bio.ValidationError as exc:
            return bio_validation_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/cases/<case_id>/validation-records")
    def bio_validation_list(case_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.BioCaseRegistry().get_case(workspace_id, case_id) is None:
            return error("case not found", 404)
        return _bio.jsonify({"validation_records": _bio.ValidationRegistry().list_validations(workspace_id, case_id)})

    @bp.post("/api/bio/validations/<validation_id>/approve")
    def bio_validation_approve(validation_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.ValidationRegistry().approve_validation(workspace_id, user_id, validation_id, _bio.request.get_json(silent=True) or {})
        except _bio.ValidationError as exc:
            return bio_validation_error(exc)
        return _bio.jsonify(row)


