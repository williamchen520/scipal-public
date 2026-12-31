"""Local account, workspace and membership API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Blueprint, current_app, jsonify, request, session

from contracts.public_error import public_error
from services.security.principal import current
from services.security.authorization import legacy_actions_for_role
from services.security import login_limiter

from services.tenancy import (
    TenancyError,
    add_member,
    authenticate,
    authorize,
    create_workspace,
    get_membership,
    get_user,
    get_user_by_username,
    list_members,
    list_workspaces,
)
from services.tenancy.web import resolve_workspace

# Backward-compatible test hook: the default in-process limiter's buckets.
_LOGIN_FAILURES = login_limiter.default_memory_limiter().buckets


def build_tenancy_blueprint(*, db_path: str | Path, log: Any = None) -> Blueprint:
    bp = Blueprint("tenancy", __name__)
    db = str(db_path)

    def current_user_id() -> str | None:
        return session.get("user_id")

    def error(message: str, status: int = 400):
        payload, code = public_error(
            {"error": message}, status, fallback="login temporarily unavailable"
        )
        return jsonify(payload), code

    @bp.post("/api/auth/login")
    def login():
        body = request.get_json(silent=True) or {}
        username = str(body.get("username") or "")
        client_ip = request.remote_addr or "unknown"
        try:
            user_decision, ip_decision = login_limiter.reserve_attempt(
                username, client_ip
            )
        except login_limiter.LoginLimiterUnavailable:
            current_app.logger.warning("login rate limiter unavailable")
            return error("login temporarily unavailable", 503)
        if not user_decision.allowed or not ip_decision.allowed:
            retry_after = max(user_decision.retry_after, ip_decision.retry_after)
            response = error("too many login attempts; retry later", 429)
            response[0].headers["Retry-After"] = str(max(1, int(retry_after + 0.999)))
            return response
        user = authenticate(username, str(body.get("password") or ""), db_path=db)
        if not user:
            return error("invalid username or password", 401)
        try:
            login_limiter.record_success(username, client_ip)
        except login_limiter.LoginLimiterUnavailable:
            current_app.logger.warning("login rate limiter could not record success")
        session.clear()
        session["user_id"] = user["user_id"]
        session.permanent = False
        workspaces = list_workspaces(user["user_id"], db_path=db)
        if workspaces:
            workspace_id = workspaces[0]["workspace_id"]
            session["workspace_id"] = workspace_id
        return jsonify({"user": user, "workspaces": workspaces})

    @bp.post("/api/auth/logout")
    def logout():
        session.clear()
        return jsonify({"ok": True})

    @bp.get("/api/auth/me")
    def me():
        principal = current()
        user_id = current_user_id() or (principal.user_id if principal is not None else None)
        if not user_id:
            return error("authentication required", 401)
        user = get_user(user_id, db_path=db) or {}
        default_workspace = principal.workspace_id if principal is not None else None
        return jsonify(
            {
                "user_id": user_id,
                "username": user.get("username"),
                "display_name": user.get("display_name"),
                "workspace_id": resolve_workspace(default=default_workspace, db_path=db),
                "workspaces": list_workspaces(user_id, db_path=db),
            }
        )

    @bp.post("/api/auth/workspace")
    def switch_workspace():
        user_id = current_user_id()
        if not user_id:
            return error("authentication required", 401)
        body = request.get_json(silent=True) or {}
        workspace_id = str(body.get("workspace_id") or "")
        if not authorize(user_id, workspace_id, "read", db_path=db):
            return error("workspace access denied", 403)
        session["workspace_id"] = workspace_id
        return jsonify({"workspace_id": workspace_id})

    @bp.get("/api/workspaces")
    def workspaces():
        user_id = current_user_id()
        if not user_id:
            return error("authentication required", 401)
        return jsonify({"workspaces": list_workspaces(user_id, db_path=db)})

    @bp.post("/api/workspaces")
    def create():
        user_id = current_user_id()
        if not user_id:
            return error("authentication required", 401)
        body = request.get_json(silent=True) or {}
        try:
            workspace = create_workspace(str(body.get("name") or ""), user_id, db_path=db)
        except TenancyError as exc:
            return error(str(exc), 400)
        return jsonify(workspace), 201

    @bp.get("/api/workspaces/<workspace_id>/members")
    def members(workspace_id: str):
        user_id = current_user_id()
        if not user_id:
            return error("authentication required", 401)
        if not authorize(user_id, workspace_id, "read", db_path=db):
            return error("workspace access denied", 403)
        return jsonify({"members": list_members(workspace_id, db_path=db)})

    @bp.post("/api/workspaces/<workspace_id>/members")
    def add(workspace_id: str):
        user_id = current_user_id()
        if not user_id:
            return error("authentication required", 401)
        if not authorize(user_id, workspace_id, "manage_members", db_path=db):
            return error("workspace management denied", 403)
        body = request.get_json(silent=True) or {}
        username = str(body.get("username") or "").strip()
        role = str(body.get("role") or "member")
        target = get_user_by_username(username, db_path=db)
        if not target:
            return error("user not found", 404)
        try:
            membership = add_member(workspace_id, target["user_id"], role, actor_user_id=user_id, db_path=db)
        except TenancyError as exc:
            return error(str(exc), 400)
        return jsonify(
            {
                "workspace_id": membership.workspace_id,
                "user_id": membership.user_id,
                "role": membership.role,
                "status": membership.status,
            }
        ), 201

    @bp.get("/api/workspaces/<workspace_id>/role")
    def role(workspace_id: str):
        user_id = current_user_id()
        if not user_id:
            return error("authentication required", 401)
        membership = get_membership(workspace_id, user_id, db_path=db)
        if not membership:
            return error("workspace access denied", 403)
        return jsonify(
            {
                "workspace_id": membership.workspace_id,
                "role": membership.role,
                "actions": legacy_actions_for_role(membership.role),
            }
        )

    return bp
