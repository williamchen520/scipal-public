"""Bio code workspace, derivation, release, and approval routes."""
from __future__ import annotations

def register_routes(bp, context, error, _bio) -> None:
    # route group
    def workspace_error(exc: _bio.CodeWorkspaceError):
        return _bio.jsonify({"error": str(exc), "code": exc.code}), 400

    @bp.post("/api/bio/code-workspaces")
    def code_workspaces_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = _bio.request.get_json(silent=True) or {}
        try:
            row = _bio.CodeWorkspaceRegistry().create_workspace(workspace_id, user_id, payload)
        except _bio.CodeWorkspaceError as exc:
            return workspace_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/code-workspaces")
    def code_workspaces_list():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        return _bio.jsonify({"code_workspaces": _bio.CodeWorkspaceRegistry().list_workspaces(workspace_id)})

    @bp.get("/api/bio/code-workspaces/<code_workspace_id>")
    def code_workspaces_detail(code_workspace_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = _bio.CodeWorkspaceRegistry().get_workspace(workspace_id, code_workspace_id)
        if row is None:
            return error("code workspace not found", 404)
        return _bio.jsonify(row)

    @bp.post("/api/bio/code-workspaces/<code_workspace_id>/derivations")
    def code_derivations_create(code_workspace_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        payload = _bio.request.get_json(silent=True) or {}
        try:
            registry = _bio.CodeWorkspaceRegistry()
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
        except _bio.CodeWorkspaceError as exc:
            return workspace_error(exc)
        return _bio.jsonify(row), 201

    @bp.get("/api/bio/code-derivations/<derivation_id>")
    def code_derivations_detail(derivation_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = _bio.CodeWorkspaceRegistry().get_derivation(workspace_id, derivation_id)
        if row is None:
            return error("code derivation not found", 404)
        return _bio.jsonify(row)


    def tool_release_error(exc: _bio.ToolReleaseError):
        status = 404 if exc.code in {"tool_release_not_found", "derivation_not_found"} else 400
        return _bio.jsonify({"error": str(exc), "code": exc.code}), status

    @bp.post("/api/bio/tool-releases")
    def tool_releases_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        _bio.require_human_action()
        payload = _bio.request.get_json(silent=True) or {}
        approval_id = str(
            payload.get("approval_id") or _bio.request.headers.get("X-SCIPAL-Approval-Id") or ""
        )
        if approval_id:
            payload["approval_id"] = approval_id
        try:
            row = _bio.ToolReleaseRegistry().create_from_derivation(workspace_id, user_id, payload)
        except (_bio.ToolReleaseError, ValueError) as exc:
            return tool_release_error(exc) if isinstance(exc, _bio.ToolReleaseError) else error(str(exc))
        return _bio.jsonify(row), 201

    @bp.post("/api/bio/approvals")
    def approvals_create():
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        _bio.require_human_action()
        payload = _bio.request.get_json(silent=True) or {}
        try:
            record = _bio.ApprovalRegistry().create(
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
        except (_bio.ApprovalError, ValueError, TypeError) as exc:
            return _bio.jsonify({
                "error": str(exc),
                "code": getattr(exc, "code", "invalid_request"),
            }), 400
        return _bio.jsonify(record.as_dict()), 201

    @bp.post("/api/bio/approvals/<approval_id>/revoke")
    def approvals_revoke(approval_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        _bio.require_human_action()
        payload = _bio.request.get_json(silent=True) or {}
        try:
            record = _bio.ApprovalRegistry().revoke(
                approval_id, user_id, str(payload.get("reason") or ""),
                workspace_id=workspace_id,
            )
        except _bio.ApprovalError as exc:
            status = 404 if exc.code == "approval_not_found" else (
                409 if exc.code in {
                    "approval_not_active", "approval_signature_invalid",
                    "approval_workspace_mismatch",
                } else 400
            )
            return _bio.jsonify({"error": str(exc), "code": exc.code}), status
        return _bio.jsonify(record.as_dict())

    @bp.post("/api/bio/tool-releases/<tool_id>/<version>/approve")
    def tool_releases_approve(tool_id: str, version: str):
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
            row = _bio.ToolReleaseRegistry().approve(
                workspace_id, user_id, tool_id, version,
                approval_id=approval_id, approval_scope=approval_scope,
            )
        except _bio.ToolReleaseError as exc:
            return tool_release_error(exc)
        return _bio.jsonify(row)

    @bp.get("/api/bio/tool-releases/<tool_id>/<version>")
    def tool_releases_detail(tool_id: str, version: str):
        user_id, workspace_id = context()
        if not user_id:
            return error("authentication required", 401)
        if not workspace_id:
            return error("workspace access denied", 403)
        row = _bio.ToolReleaseRegistry().get(workspace_id, tool_id, version)
        if row is None:
            return error("tool release not found", 404)
        return _bio.jsonify(row)



