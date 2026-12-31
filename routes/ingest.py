"""Async ingest routes: submit returns a task_id immediately, status is polled.

Kept separate from ``api_server`` so the service can be injected in tests.
"""

from __future__ import annotations

import os
from typing import Any, Callable

from flask import Blueprint, jsonify, request, session

from services.search.ingest import IngestQueueFull
from services.security.principal import current
from services.security.path_guard import PathGuardError, validate_pmcid


def build_ingest_blueprint(
    *,
    get_service: Callable[[], Any],
    log: Any,
    embed_rows: Callable[[list[dict[str, Any]]], int] | None = None,
) -> Blueprint:
    bp = Blueprint("ingest", __name__, url_prefix="/api")

    def identity() -> tuple[str, str]:
        principal = current()
        if principal is not None and principal.workspace_id:
            return principal.user_id or "system", principal.workspace_id
        requested_by = (
            str(session.get("user_id") or "")
            or os.environ.get("SCIPAL_INTERNAL_USER_ID", "").strip()
            or "system"
        )
        workspace_id = (
            request.headers.get("X-SCIPAL-Workspace-Id", "").strip()
            or str(session.get("workspace_id") or "")
            or os.environ.get("SCIPAL_INTERNAL_WORKSPACE_ID", "").strip()
            or "ws_default"
        )
        return requested_by, workspace_id

    def internal_denied():
        expected = os.environ.get("SCIPAL_INTERNAL_TOKEN", "").strip()
        if not expected:
            return jsonify({"ok": False, "error": "internal endpoint disabled"}), 503
        supplied = request.headers.get("X-SCIPAL-Internal-Token", "").strip()
        if not supplied or supplied != expected:
            return jsonify({"ok": False, "error": "unauthorized"}), 401
        return None

    @bp.post("/embed")
    def embed():
        denied = internal_denied()
        if denied:
            return denied
        """Single-writer bridge: the worker posts paragraphs, Flask owns Chroma."""
        if embed_rows is None:
            return jsonify({"ok": False, "error": "embedding disabled"}), 503
        body = request.get_json(silent=True) or {}
        rows = body.get("rows") or []
        if not isinstance(rows, list) or not rows:
            return jsonify({"ok": False, "error": "rows must be a non-empty list"}), 400
        if len(rows) > 256:
            return jsonify({"ok": False, "error": "too many rows (max 256)"}), 400
        try:
            count = embed_rows(rows)
        except Exception as exc:  # noqa: BLE001
            log.exception("embed failed")
            return jsonify({"ok": False, "error": "embed failed"}), 500
        return jsonify({"ok": True, "count": count})

    @bp.post("/ingest")
    def start_ingest():
        denied = internal_denied()
        if denied:
            return denied
        body = request.get_json(silent=True) or {}
        pmc_ids = body.get("pmc_ids") or []
        if not isinstance(pmc_ids, list) or not pmc_ids:
            return jsonify({"ok": False, "error": "pmc_ids must be a non-empty list"}), 400
        if len(pmc_ids) > 2000:
            return jsonify({"ok": False, "error": "pmc_ids exceeds 2000"}), 413
        try:
            pmc_ids = [validate_pmcid(value) for value in pmc_ids]
            requested_by, workspace_id = identity()
            task_id = get_service().start(
                pmc_ids,
                batch_size=body.get("batch_size"),
                requested_by=requested_by,
                workspace_id=workspace_id,
            )
        except IngestQueueFull as exc:
            log.warning("ingest queue full: %s", exc)
            return jsonify({"ok": False, "error": "ingest queue is full"}), 503
        except PathGuardError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except (TypeError, ValueError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({"ok": True, "task_id": task_id}), 202

    @bp.get("/ingest/<task_id>")
    def ingest_status(task_id: str):
        denied = internal_denied()
        if denied:
            return denied
        _, workspace_id = identity()
        task = get_service().status(task_id, workspace_id=workspace_id)
        if task is None:
            return jsonify({"ok": False, "error": "task not found"}), 404
        return jsonify({"ok": True, "task": task})

    @bp.post("/ingest/<task_id>/cancel")
    def cancel_ingest(task_id: str):
        denied = internal_denied()
        if denied:
            return denied
        _, workspace_id = identity()
        if not get_service().cancel(task_id, workspace_id=workspace_id):
            return jsonify({"ok": False, "error": "task not found"}), 404
        return jsonify({"ok": True, "task_id": task_id})

    return bp
