"""Bio contract, inspection, incident, and platform routes."""
from __future__ import annotations

from contracts.public_error import public_error


def register_routes(bp, context, error, _bio) -> None:
    # route group
    def tool_contract_error(exc: _bio.ToolContractError):
        status = 404 if exc.code == "contract_not_found" else 409 if exc.code in {
            "invalid_contract_status", "contract_not_in_review"
        } else 400
        payload, status = public_error({"error": str(exc), "code": exc.code}, status)
        return _bio.jsonify(payload), status

    @bp.post("/api/bio/tool-contracts")
    def tool_contract_create():
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.ToolContractRegistry().create(workspace_id, user_id, _bio.request.get_json(silent=True) or {})
        except _bio.ToolContractError as exc:
            return tool_contract_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/tool-contracts")
    def tool_contract_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        rows = _bio.ToolContractRegistry().list(
            workspace_id,
            tool_id=str(_bio.request.args.get("tool_id") or ""),
            status=str(_bio.request.args.get("status") or ""),
        )
        return _bio.jsonify({"contracts": rows})

    @bp.get("/api/bio/tool-contracts/<contract_id>")
    def tool_contract_detail(contract_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = _bio.ToolContractRegistry().get(workspace_id, contract_id)
        if row is None:
            return error("contract not found", 404)
        return _bio.jsonify(row)

    @bp.post("/api/bio/tool-contracts/<contract_id>/submit")
    def tool_contract_submit(contract_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.ToolContractRegistry().submit(workspace_id, user_id, contract_id)
        except _bio.ToolContractError as exc:
            return tool_contract_error(exc)
        return _bio.jsonify(row)

    @bp.post("/api/bio/tool-contracts/<contract_id>/approve")
    def tool_contract_approve(contract_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = _bio.request.get_json(silent=True) or {}
        try:
            row = _bio.ToolContractRegistry().approve(workspace_id, user_id, contract_id, str(payload.get("rationale") or ""))
        except _bio.ToolContractError as exc:
            return tool_contract_error(exc)
        return _bio.jsonify(row)

    @bp.post("/api/bio/tool-contracts/<contract_id>/deprecate")
    def tool_contract_deprecate(contract_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.ToolContractRegistry().deprecate(workspace_id, user_id, contract_id)
        except _bio.ToolContractError as exc:
            return tool_contract_error(exc)
        return _bio.jsonify(row)


    @bp.post("/api/bio/tool-contracts/inspect")
    def tool_contract_inspect():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            draft = _bio.ToolInspector().inspect(_bio.request.get_json(silent=True) or {})
        except _bio.ToolInspectorError as exc:
            return _bio.jsonify({"error": str(exc), "code": exc.code}), 400
        episode = None
        persistence = {"status": "recorded"}
        try:
            episode = _bio.ToolInspectionMemoryStore().record_episode(workspace_id, user_id, draft)
        except _bio.InspectionMemoryError as exc:
            if exc.code != "invalid_episode":
                return _bio.jsonify({"error": str(exc), "code": exc.code}), 400
            persistence = {"status": "skipped", "reason": str(exc)}
        return _bio.jsonify({
            "draft": draft,
            "episode": episode,
            "memory_persistence": persistence,
            "status": "inspection_draft_requires_human_review",
        }), 200

    def tool_inspection_error(exc: _bio.InspectionMemoryError):
        if exc.code in {"episode_not_found", "skill_not_found"}:
            return _bio.jsonify({"error": str(exc), "code": exc.code}), 404
        if exc.code in {"invalid_skill_status", "invalid_episode_status"}:
            return _bio.jsonify({"error": str(exc), "code": exc.code}), 409
        return _bio.jsonify({"error": str(exc), "code": exc.code}), 400

    @bp.get("/api/bio/tool-inspections/episodes")
    def tool_inspection_episodes():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            episodes = _bio.ToolInspectionMemoryStore().list_episodes(
                workspace_id,
                tool_id=str(_bio.request.args.get("tool_id") or "").strip(),
                status=str(_bio.request.args.get("status") or "").strip(),
            )
        except _bio.InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        return _bio.jsonify({"episodes": episodes})

    @bp.get("/api/bio/tool-inspections/episodes/<episode_id>")
    def tool_inspection_episode_detail(episode_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            episode = _bio.ToolInspectionMemoryStore().get_episode(workspace_id, episode_id)
        except _bio.InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        if episode is None:
            return _bio.jsonify({"error": "episode not found", "code": "episode_not_found"}), 404
        return _bio.jsonify({"episode": episode})

    @bp.post("/api/bio/tool-inspections/episodes/<episode_id>/feedback")
    def tool_inspection_episode_feedback(episode_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = _bio.request.get_json(silent=True) or {}
        try:
            episode = _bio.ToolInspectionMemoryStore().record_feedback(
                workspace_id, user_id, episode_id,
                outcome=str(payload.get("outcome") or ""),
                cause=str(payload.get("cause") or ""),
                detail=str(payload.get("detail") or ""),
                evidence_refs=payload.get("evidence_refs") or [],
            )
        except _bio.InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        verdict = "supported" if episode.get("status") == "reviewed" else "refuted"
        review = _bio.BioCaseRegistry().add_review(workspace_id, user_id, {
            "subject_type": "tool_inspection_episode",
            "subject_id": episode_id,
            "verdict": verdict,
            "evidence_refs": payload.get("evidence_refs") or [],
            "next_action": str(payload.get("detail") or payload.get("cause") or ""),
        })
        return _bio.jsonify({"episode": episode, "review": review})

    @bp.get("/api/bio/tool-inspections/skills")
    def tool_inspection_skills():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            skills = _bio.ToolInspectionMemoryStore().list_skills(
                workspace_id,
                tool_id=str(_bio.request.args.get("tool_id") or "").strip(),
                status=str(_bio.request.args.get("status") or "").strip(),
            )
        except _bio.InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        return _bio.jsonify({"skills": skills})

    @bp.post("/api/bio/tool-inspections/skills")
    def tool_inspection_skill_propose():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            skill = _bio.ToolInspectionMemoryStore().propose_skill(
                workspace_id, user_id, _bio.request.get_json(silent=True) or {},
            )
        except _bio.InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        return _bio.jsonify({"skill": skill}), 201

    @bp.post("/api/bio/tool-inspections/skills/<skill_id>/<int:version>/review")
    def tool_inspection_skill_review(skill_id: str, version: int):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = _bio.request.get_json(silent=True) or {}
        try:
            skill = _bio.ToolInspectionMemoryStore().review_skill(
                workspace_id, user_id, skill_id, version,
                decision=str(payload.get("decision") or ""),
                reason=str(payload.get("reason") or ""),
            )
        except _bio.InspectionMemoryError as exc:
            return tool_inspection_error(exc)
        verdict = "supported" if skill.get("status") == "approved" else "refuted"
        review = _bio.BioCaseRegistry().add_review(workspace_id, user_id, {
            "subject_type": "tool_inspection_skill",
            "subject_id": f"{skill_id}@{version}",
            "verdict": verdict,
            "next_action": str(payload.get("reason") or ""),
        })
        return _bio.jsonify({"skill": skill, "review": review})


    def incident_error(exc: _bio.IncidentError):
        status = 404 if exc.code in {"incident_not_found", "repair_not_found", "rerun_not_found"} else 409 if exc.code in {
            "incident_closed", "repair_not_proposed", "repair_not_approved", "rerun_not_completed", "closure_evidence_required"
        } else 400
        payload, status = public_error({"error": str(exc), "code": exc.code}, status)
        return _bio.jsonify(payload), status

    @bp.post("/api/bio/incidents")
    def bio_incident_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.IncidentRegistry().report(workspace_id, user_id, _bio.request.get_json(silent=True) or {})
        except _bio.IncidentError as exc:
            return incident_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/incidents")
    def bio_incident_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        status = str(_bio.request.args.get("status") or "").strip()
        return _bio.jsonify({"incidents": _bio.IncidentRegistry().list_incidents(workspace_id, status=status)})

    @bp.get("/api/bio/incidents/<incident_id>")
    def bio_incident_detail(incident_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = _bio.IncidentRegistry().get_incident(workspace_id, incident_id)
        if row is None:
            return error("incident not found", 404)
        return _bio.jsonify(row)

    @bp.get("/api/bio/incidents/<incident_id>/repairs")
    def bio_incident_repairs(incident_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        if _bio.IncidentRegistry().get_incident(workspace_id, incident_id) is None:
            return error("incident not found", 404)
        return _bio.jsonify({"repairs": _bio.IncidentRegistry().list_repairs(workspace_id, incident_id)})

    @bp.post("/api/bio/incidents/<incident_id>/repairs")
    def bio_repair_create(incident_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.IncidentRegistry().add_repair(workspace_id, user_id, incident_id, _bio.request.get_json(silent=True) or {})
        except _bio.IncidentError as exc:
            return incident_error(exc)
        return _bio.jsonify(row), 201

    @bp.post("/api/bio/repairs/<repair_id>/approve")
    def bio_repair_approve(repair_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.IncidentRegistry().approve_repair(workspace_id, user_id, repair_id, _bio.request.get_json(silent=True) or {})
        except _bio.IncidentError as exc:
            return incident_error(exc)
        return _bio.jsonify(row)

    @bp.post("/api/bio/incidents/<incident_id>/close")
    def bio_incident_close(incident_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.IncidentRegistry().close_incident(workspace_id, user_id, incident_id, _bio.request.get_json(silent=True) or {})
        except _bio.IncidentError as exc:
            return incident_error(exc)
        return _bio.jsonify(row)


    @bp.post("/api/bio/incidents/<incident_id>/resume")
    def bio_incident_resume(incident_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.IncidentRegistry().resume_incident(workspace_id, user_id, incident_id, _bio.request.get_json(silent=True) or {})
        except _bio.IncidentError as exc:
            return incident_error(exc)
        return _bio.jsonify(row), 201


    @bp.get("/api/bio/platform/readiness")
    def bio_platform_readiness():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return _bio.jsonify(_bio.platform_readiness(workspace_id))


    @bp.post("/api/bio/tool-contracts/<contract_id>/retire")
    def tool_contract_retire(contract_id: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            row = _bio.ToolContractRegistry().retire(workspace_id, user_id, contract_id)
        except _bio.ToolContractError as exc:
            return tool_contract_error(exc)
        return _bio.jsonify(row)

    @bp.post("/api/bio/tool-releases/<tool_id>/<version>/retire")
    def tool_releases_retire(tool_id: str, version: str):
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = _bio.request.get_json(silent=True) or {}
        approval_id = str(
            payload.get("approval_id") or _bio.request.headers.get("X-SCIPAL-Approval-Id") or ""
        )
        approval_scope = str(payload.get("approval_scope") or "")
        try:
            row = _bio.ToolReleaseRegistry().retire(
                workspace_id, user_id, tool_id, version,
                approval_id=approval_id, approval_scope=approval_scope,
            )
        except _bio.ToolReleaseError as exc:
            payload, status = public_error(
                {"error": str(exc), "code": exc.code},
                404 if exc.code == "tool_release_not_found" else 409,
            )
            return _bio.jsonify(payload), status
        return _bio.jsonify(row)


    @bp.get("/api/bio/platform/audit-report")
    def bio_platform_audit_report():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        try:
            limit = int(_bio.request.args.get("limit") or 10)
        except ValueError:
            limit = 10
        return _bio.jsonify(_bio.platform_audit_report(workspace_id, limit=limit))


    @bp.post("/api/bio/platform/refresh-providers")
    def bio_platform_refresh_providers():
        _bio.require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return _bio.jsonify({"providers": _bio.refresh_provider_health()})

