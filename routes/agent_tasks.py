"""S9 Phase 1: durable agent task API. No worker."""
from __future__ import annotations

import json
import os
import uuid
from typing import Any

from flask import Blueprint, jsonify, request

from contracts.public_error import public_error
from services.db.pg_pool import core_connection
from services.scheduler.task_trace import reconstruct, trace_event
from services.scheduler.project_quota import (
    ProjectQuotaError,
    ProjectQuotaService,
    parse_priority,
)
from services.security.human_action import require_human_action
from services.security.principal import actor_for_write, current

MODES = {"research", "engineering"}
# Only types with an actual scheduler worker branch are accepted here.
# literature_review / evidence_check are intentionally rejected until implemented.
TYPES = {
    "paper_analysis",
    "code_rag",
    "hypothesis_collect",
    "plugin_run",
    "plugin_dag",
    "bio_code_author",
    "agent_loop",
    "agent_async",
    "agent_async_result",
}
TERMINAL = {"completed", "failed", "cancelled"}


def _error(message: str, code: int = 400) -> tuple[Any, int]:
    payload, status = public_error({"error": message}, code)
    return jsonify(payload), status


def _json(value: Any) -> Any:
    if value is None:
        return {}
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return {}
    return value


def _trace(task: dict[str, Any], event: str) -> None:
    try:
        trace_event(
            str(task.get("task_id") or ""),
            event,
            run_id=str(task.get("run_id") or ""),
            status=str(task.get("status") or ""),
            worker="api",
        )
    except Exception:  # noqa: BLE001
        pass


def _row(row: Any) -> dict[str, Any]:
    task = dict(row)
    task["input"] = _json(task.pop("input_json", {}))
    task["result"] = _json(task.pop("result_json", None))
    return task


def build_agent_tasks_blueprint() -> Blueprint:
    bp = Blueprint("agent_tasks", __name__, url_prefix="/api/agent-tasks")

    @bp.before_request
    def _auth() -> Any:
        if current() is None:
            return _error("unauthorized", 401)
        return None

    @bp.post("")
    def create():
        data = request.get_json(silent=True) or {}
        mode = str(data.get("mode") or "").strip()
        task_type = str(data.get("type") or "").strip()
        if mode not in MODES:
            return _error("mode must be research or engineering")
        if task_type not in TYPES:
            return _error("unsupported task type")
        payload = data.get("input")
        if payload is not None and not isinstance(payload, dict):
            return _error("input must be an object")
        if data.get("priority") is not None:
            try:
                payload = {**(payload or {}), "priority": parse_priority(data.get("priority"))}
            except ProjectQuotaError as exc:
                return _error(str(exc), 400)
        elif (payload or {}).get("priority") is not None:
            try:
                payload = {**payload, "priority": parse_priority(payload.get("priority"))}
            except ProjectQuotaError as exc:
                return _error(str(exc), 400)
        principal = current()
        created_by = principal.user_id if principal is not None else "local"
        project_id = str(data.get("project_id") or (payload or {}).get("project_id") or "").strip()
        priority_value = (
            data.get("priority") if data.get("priority") is not None
            else (payload or {}).get("priority")
        )
        raw_timeout = data.get("timeout_seconds")
        if raw_timeout in (None, ""):
            timeout = 3600
        else:
            try:
                timeout = int(raw_timeout)
            except (TypeError, ValueError):
                return _error("timeout_seconds must be an integer 1..86400")
        if timeout < 1 or timeout > 86400:
            return _error("timeout_seconds must be 1..86400")
        key = str(data.get("idempotency_key") or "").strip() or None
        with core_connection() as pg:
            if key:
                existing = pg.execute(
                    "SELECT * FROM agent_tasks WHERE idempotency_key=%s", (key,)
                ).fetchone()
                if existing:
                    return jsonify(_row(existing)), 200
            if project_id:
                try:
                    admission = ProjectQuotaService().admission_in_transaction(
                        pg,
                        project_id,
                        task_type=task_type,
                        priority=priority_value,
                        actor=created_by,
                    )
                except ProjectQuotaError as exc:
                    return _error(str(exc), 400)
                if admission.action == "reject":
                    return jsonify({
                        "error": "project queue quota exceeded",
                        "code": admission.reason,
                        "decision": admission.as_dict(),
                    }), 429
                payload = {
                    **(payload or {}),
                    "project_id": project_id,
                    "priority": admission.priority,
                    "quota_admission": admission.as_dict(),
                }
            task_id = "task_" + uuid.uuid4().hex[:16]
            run_id = "run_" + uuid.uuid4().hex[:16]
            row = pg.execute(
                """
                INSERT INTO agent_tasks
                  (task_id,run_id,mode,type,status,input_json,idempotency_key,created_by)
                VALUES (%s,%s,%s,%s,'queued',%s::jsonb,%s,%s)
                ON CONFLICT (idempotency_key) DO NOTHING
                RETURNING *
                """,
                (task_id, run_id, mode, task_type, json.dumps(payload or {}), key, created_by),
            ).fetchone()
            if row is None and key:
                pg.rollback()
                existing = pg.execute(
                    "SELECT * FROM agent_tasks WHERE idempotency_key=%s", (key,)
                ).fetchone()
                if existing:
                    return jsonify(_row(existing)), 200
                return _error("task idempotency conflict; retry", 409)
            pg.commit()
            _trace(_row(row), "created")
            return jsonify(_row(row)), 201

    @bp.get("/<task_id>")
    def detail(task_id: str):
        with core_connection() as pg:
            row = pg.execute("SELECT * FROM agent_tasks WHERE task_id=%s", (task_id,)).fetchone()
        if not row:
            return _error("task not found", 404)
        result = _row(row)
        include_trace = str(request.args.get("trace") or "").strip().lower() in {
            "1", "true", "yes", "on",
        }
        if include_trace:
            result["trace"] = reconstruct(task_id)
        return jsonify(result)

    @bp.post("/<task_id>/cancel")
    def cancel(task_id: str):
        with core_connection() as pg:
            row = pg.execute(
                "SELECT * FROM agent_tasks WHERE task_id=%s FOR UPDATE", (task_id,)
            ).fetchone()
            if not row:
                return _error("task not found", 404)
            status = str(row["status"])
            if status in TERMINAL:
                return _error(f"task already {status}", 409)
            if status == "running":
                return _error("running task requires cooperative cancel; not supported in Phase 1", 409)
            updated = pg.execute(
                "UPDATE agent_tasks SET status='cancelled', updated_at=now() "
                "WHERE task_id=%s RETURNING *",
                (task_id,),
            ).fetchone()
            pg.commit()
        _trace(_row(updated), "cancelled")
        return jsonify(_row(updated))

    @bp.post("/<task_id>/decision")
    def decision(task_id: str):
        require_human_action()
        data = request.get_json(silent=True) or {}
        value = str(data.get("decision") or "").strip()
        principal = current()
        actor = actor_for_write("anonymous")
        reason = str(data.get("reason") or "")
        personal_self_approval = bool(data.get("personal_self_approval", False))
        try:
            from services.scheduler.hitl import decide

            result = decide(
                task_id, value, actor=actor, reason=reason,
                personal_self_approval=personal_self_approval,
            )
        except ValueError as exc:
            return _error(str(exc), 409)
        _trace(_row(result["task"]), "decision")
        return jsonify(result)

    return bp
