"""protocols.io P1 routes: import one protocol, list, detail, runs, attachments."""

from __future__ import annotations

import os
from typing import Any, Callable

from flask import Blueprint, Response, jsonify, request

from contracts.limits import clamp_int
from services.security.principal import current


def build_protocols_blueprint(
    *,
    get_service: Callable[[], Any],
    log: Any,
    get_review_repo: Callable[[], Any] | None = None,
) -> Blueprint:
    bp = Blueprint("protocols", __name__, url_prefix="/api")

    def workspace_id() -> str:
        principal = current()
        if principal is not None and principal.workspace_id:
            return principal.workspace_id
        return request.headers.get("X-SCIPAL-Workspace-Id", "").strip() or "ws_default"

    def actor_id() -> str:
        principal = current()
        if principal is not None and principal.user_id:
            return principal.user_id
        return os.environ.get("SCIPAL_INTERNAL_USER_ID", "").strip() or "system"

    @bp.post("/protocols/import")
    def import_protocol():
        body = request.get_json(silent=True) or {}
        payload = body.get("payload")
        service = get_service()
        try:
            if isinstance(payload, dict):
                result = service.import_payload(payload, url=str(body.get("url") or ""))
            else:
                protocol_id = str(body.get("protocol_id") or body.get("id") or "").strip()
                if not protocol_id:
                    return jsonify({"ok": False, "error": "protocol_id required"}), 400
                result = service.import_protocol(protocol_id)
        except (RuntimeError, ValueError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        except Exception as exc:  # noqa: BLE001
            log.exception("protocol import failed")
            return jsonify({"ok": False, "error": "protocol import failed"}), 500
        return jsonify({"ok": True, **result})

    @bp.get("/protocols")
    def list_protocols():
        try:
            limit = max(1, min(int(request.args.get("limit", 50)), 200))
        except (TypeError, ValueError):
            limit = 50
        offset = clamp_int("offset", 0, 0, 10_000, request.args.get("offset"))
        query = str(request.args.get("q") or "").strip()
        service = get_service()
        rows = service.list(limit, offset, query, workspace_id=workspace_id())
        total = service.count(query, workspace_id=workspace_id())
        return jsonify(
            {"ok": True, "count": len(rows), "total": total, "offset": offset, "protocols": rows}
        )

    @bp.get("/protocols/<protocol_id>")
    def get_protocol(protocol_id: str):
        record = get_service().get(protocol_id, workspace_id=workspace_id())
        if record is None:
            return jsonify({"ok": False, "error": "protocol not found"}), 404
        return jsonify({"ok": True, "protocol": record})

    @bp.post("/protocols/<protocol_id>/runs")
    def add_run(protocol_id: str):
        service = get_service()
        if service.get(protocol_id, workspace_id=workspace_id()) is None:
            return jsonify({"ok": False, "error": "protocol not found"}), 404
        body = request.get_json(silent=True) or {}
        run = service.add_run(
            protocol_id,
            title=str(body.get("title") or ""),
            operator=str(body.get("operator") or ""),
            run_date=str(body.get("run_date") or ""),
            status=str(body.get("status") or "planned"),
            result=str(body.get("result") or ""),
            notes=str(body.get("notes") or ""),
            done_steps=body.get("done_steps"),
            workspace_id=workspace_id(),
            created_by=actor_id(),
        )
        return jsonify({"ok": True, "run": run})

    @bp.get("/protocols/<protocol_id>/runs")
    def list_runs(protocol_id: str):
        try:
            limit = max(1, min(int(request.args.get("limit", 50)), 200))
        except (TypeError, ValueError):
            limit = 50
        rows = get_service().list_runs(protocol_id, limit, workspace_id=workspace_id())
        return jsonify({"ok": True, "count": len(rows), "runs": rows})

    @bp.get("/experiments")
    def recent_runs():
        try:
            limit = max(1, min(int(request.args.get("limit", 20)), 100))
        except (TypeError, ValueError):
            limit = 20
        rows = get_service().recent_runs(limit, workspace_id=workspace_id())
        return jsonify({"ok": True, "count": len(rows), "runs": rows})

    @bp.patch("/experiments/<run_id>")
    def update_run(run_id: str):
        body = request.get_json(silent=True) or {}
        run = get_service().update_run(run_id, workspace_id=workspace_id(), **body)
        if run is None:
            return jsonify({"ok": False, "error": "run not found or no fields"}), 404
        return jsonify({"ok": True, "run": run})

    @bp.delete("/experiments/<run_id>")
    def delete_run(run_id: str):
        if not get_service().delete_run(run_id, workspace_id=workspace_id()):
            return jsonify({"ok": False, "error": "run not found"}), 404
        return jsonify({"ok": True})

    @bp.post("/experiments/<run_id>/attachments")
    def upload_attachment(run_id: str):
        upload = request.files.get("file")
        if upload is None:
            return jsonify({"ok": False, "error": "file is required"}), 400
        try:
            record = get_service().add_attachment(
                run_id,
                upload.filename or "file",
                upload.mimetype or "application/octet-stream",
                upload.read(),
                workspace_id=workspace_id(),
                created_by=actor_id(),
            )
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({"ok": True, "file": record})

    @bp.get("/experiments/<run_id>/attachments")
    def list_attachments(run_id: str):
        rows = get_service().list_attachments(run_id, workspace_id=workspace_id())
        return jsonify({"ok": True, "count": len(rows), "files": rows})

    @bp.get("/experiments/<run_id>/attachments/<file_id>")
    def download_attachment(run_id: str, file_id: str):
        path = get_service().attachment_path(run_id, file_id, workspace_id=workspace_id())
        if path is None:
            return jsonify({"ok": False, "error": "file not found"}), 404
        from flask import send_file

        return send_file(path, as_attachment=True, download_name=path.name)

    @bp.delete("/experiments/<run_id>/attachments/<file_id>")
    def delete_attachment(run_id: str, file_id: str):
        if not get_service().delete_attachment(run_id, file_id, workspace_id=workspace_id()):
            return jsonify({"ok": False, "error": "file not found"}), 404
        return jsonify({"ok": True})

    @bp.get("/protocols/<protocol_id>/export")
    def export_protocol(protocol_id: str):
        content = get_service().export_markdown(protocol_id)
        if content is None:
            return jsonify({"ok": False, "error": "protocol not found"}), 404
        filename = f"protocol_{protocol_id}.md"
        return Response(
            content,
            mimetype="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @bp.post("/reviews/<review_id>/to-protocol")
    def review_to_protocol(review_id: str):
        if get_review_repo is None:
            return jsonify({"ok": False, "error": "review repository not configured"}), 501
        review = get_review_repo().get(review_id)
        if review is None:
            return jsonify({"ok": False, "error": "review not found"}), 404
        from services.protocols.from_review import build_protocol_payload

        payload = build_protocol_payload(review)
        if not payload["protocol"]["steps"]:
            return jsonify({"ok": False, "error": "未找到方法类句子"}), 400
        result = get_service().import_payload(payload)
        return jsonify({"ok": True, **result, "draft": True})

    return bp
