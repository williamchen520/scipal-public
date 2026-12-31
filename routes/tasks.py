"""Unified-task read routes (list / detail / SSE), extracted from api_server."""

from __future__ import annotations

import json
from typing import Any, Callable

from flask import Blueprint, Response, jsonify, request

from services.review.task_common import PERSISTED_TASK_TYPES
from services.security.principal import current


def _task_visible(task: Any, principal: Any) -> bool:
    """Hide tasks owned by another subject; legacy rows without owner stay shared."""
    if principal is None:
        return True
    if not isinstance(task, dict):
        return False
    owner = task.get("owner")
    workspace = task.get("workspace_id")
    task_type = task.get("task_type") or task.get("type")
    if owner is None and task_type in PERSISTED_TASK_TYPES:
        # Pre-migration review/QA tasks have no owner: keep them legacy-invisible.
        return False
    if owner is not None and str(owner) != principal.user_id:
        return False
    if workspace is not None and str(workspace) != principal.workspace_id:
        return False
    return True


def build_tasks_blueprint(
    *,
    list_tasks: Callable[..., list],
    get_task: Callable[[str], Any],
    subscribe: Callable[[str], Any],
) -> Blueprint:
    bp = Blueprint("tasks", __name__, url_prefix="/api")

    @bp.get("/tasks")
    def list_all():
        task_type = request.args.get("type")
        status = request.args.get("status")
        try:
            limit = max(1, min(int(request.args.get("limit", 50)), 200))
        except (TypeError, ValueError):
            limit = 50
        tasks = list_tasks(task_type=task_type, status=status, limit=limit)
        principal = current()
        tasks = [row for row in tasks if _task_visible(row, principal)]
        return jsonify({"tasks": tasks, "count": len(tasks)})

    @bp.get("/tasks/<task_id>")
    def detail(task_id: str):
        task = get_task(task_id)
        principal = current()
        if not task or not _task_visible(task, principal):
            return jsonify({"error": "task not found"}), 404
        return jsonify(task)

    @bp.get("/tasks/<task_id>/events")
    def events(task_id: str):
        principal = current()
        if principal is not None:
            task = get_task(task_id)
            if not task or not _task_visible(task, principal):
                return jsonify({"error": "task not found"}), 404

        def generate():
            for event, data in subscribe(task_id):
                yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

        return Response(generate(), mimetype="text/event-stream")

    return bp
