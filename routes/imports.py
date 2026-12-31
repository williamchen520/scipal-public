"""Single-tenant import session API."""

from __future__ import annotations

from flask import Blueprint, jsonify, request, session

from contracts.public_error import public_error
from services.imports import session as import_session
from services.imports.code_lane import CodeLaneAdapter
from services.imports.orchestrator import process_import
from services.imports.paper_lane import PaperLaneAdapter
from services.imports.queue import QueueError, requeue
from services.imports.upload import UploadError, save_local_paths, save_uploaded_files
from services.tenancy.context import context_from_env
from services.tenancy.web import auth_required
from services.security.principal import current
from services.security.object_acl import ObjectRef, authorize_object


def build_imports_blueprint() -> Blueprint:
    bp = Blueprint("imports", __name__)

    def _tenant() -> str:
        # Bind the import session to the caller's workspace.  Falling back to the
        # process-wide SCIPAL_TENANT_ID made every workspace share one tenant and
        # defeated the tenant isolation checks below.
        principal = current()
        workspace = str(getattr(principal, "workspace_id", "") or "").strip()
        if workspace:
            return workspace
        return context_from_env().tenant_id

    def _allowed() -> bool:
        return current() is not None or not auth_required()

    def _auth_error():
        return jsonify(
            {
                "error": "unauthorized",
                "code": "auth_required",
                "hint": (
                    "Use Authorization: Bearer <SCIPAL_API_TOKEN> or "
                    "X-SCIPAL-Internal-Token: <SCIPAL_INTERNAL_TOKEN>. "
                    "Confirm the token is configured, not expired, and allowed to import."
                ),
            }
        ), 401

    def _authorize_import(row: dict, action: str = "read") -> bool:
        principal = current()
        if principal is None:
            return True
        return authorize_object(
            principal,
            action,
            ObjectRef(
                "import",
                str(row.get("import_id") or ""),
                str(principal.workspace_id or ""),
                str(row.get("created_by") or ""),
                "workspace",
            ),
        ).allowed

    @bp.post("/api/imports/local")
    def import_local_paths():
        if not _allowed():
            return _auth_error()
        payload = request.get_json(silent=True) or {}
        try:
            result = save_local_paths(
                [str(path) for path in (payload.get("paths") or [])],
                tenant_id=_tenant(),
                library_id=str(payload.get("library_id") or ""),
                origin=str(payload.get("origin") or "dsh"),
                created_by=str(session.get("user_id") or ""),
            )
        except UploadError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(result), 201

    @bp.post("/api/imports/upload")
    def upload_import():
        if not _allowed():
            return _auth_error()
        files = request.files.getlist("files")
        try:
            result = save_uploaded_files(
                files,
                tenant_id=_tenant(),
                library_id=str(request.form.get("library_id") or ""),
                origin=str(request.form.get("origin") or "dsh"),
                created_by=str(session.get("user_id") or ""),
            )
        except UploadError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(result), 201

    @bp.post("/api/imports")
    def create_import():
        if not _allowed():
            return _auth_error()
        payload = request.get_json(silent=True) or {}
        try:
            result = import_session.create_import(
                tenant_id=_tenant(),
                library_id=str(payload.get("library_id") or ""),
                origin=str(payload.get("origin") or "manual"),
                items=payload.get("items") or [],
                created_by=str(session.get("user_id") or ""),
            )
        except import_session.ImportSessionError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(result), 201

    @bp.post("/api/imports/<import_id>/enqueue")
    def enqueue_import(import_id: str):
        if not _allowed():
            return _auth_error()
        try:
            current = import_session.get_import(import_id)
            if current.get("tenant_id") != _tenant():
                return jsonify({"error": "import not found"}), 404
            if not _authorize_import(current, "write"):
                return jsonify({"error": "import not found"}), 404
            result = requeue(import_id)
        except QueueError:
            return jsonify({"error": "import is not requeueable"}), 409
        except import_session.ImportSessionError:
            return jsonify({"error": "import not found"}), 404
        return jsonify(result)

    @bp.post("/api/imports/<import_id>/process")
    def process_import_route(import_id: str):
        if not _allowed():
            return _auth_error()
        try:
            current = import_session.get_import(import_id)
            if current.get("tenant_id") != _tenant():
                return jsonify({"error": "import not found"}), 404
            if not _authorize_import(current, "write"):
                return jsonify({"error": "import not found"}), 404
            result = process_import(
                import_id,
                paper_adapter=PaperLaneAdapter(build=True),
                code_adapter=CodeLaneAdapter(build=True),
            )
        except import_session.ImportSessionError:
            return jsonify({"error": "import not found"}), 404
        return jsonify(result)

    @bp.get("/api/imports/<import_id>")
    def get_import(import_id: str):
        if not _allowed():
            return _auth_error()
        try:
            result = import_session.get_import(import_id)
        except import_session.ImportSessionError:
            return jsonify({"error": "import not found"}), 404
        if result.get("tenant_id") != _tenant():
            return jsonify({"error": "import not found"}), 404
        if not _authorize_import(result, "read"):
            return jsonify({"error": "import not found"}), 404
        return jsonify(result)

    @bp.get("/api/imports/<import_id>/items")
    def get_items(import_id: str):
        if not _allowed():
            return _auth_error()
        try:
            result = import_session.get_import(import_id)
        except import_session.ImportSessionError:
            return jsonify({"error": "import not found"}), 404
        if result.get("tenant_id") != _tenant():
            return jsonify({"error": "import not found"}), 404
        if not _authorize_import(result, "read"):
            return jsonify({"error": "import not found"}), 404
        return jsonify({"import_id": import_id, "items": result["items"]})

    @bp.patch("/api/imports/<import_id>/items/<item_id>/metadata")
    def update_item_metadata_route(import_id: str, item_id: str):
        if not _allowed():
            return _auth_error()
        payload = request.get_json(silent=True) or {}
        try:
            current = import_session.get_import(import_id)
            if current.get("tenant_id") != _tenant():
                return jsonify({"error": "import not found"}), 404
            if not _authorize_import(current, "write"):
                return jsonify({"error": "import not found"}), 404
            result = import_session.update_item_metadata(
                import_id,
                item_id,
                payload,
                actor=str(session.get("user_id") or ""),
            )
        except import_session.ImportSessionError as exc:
            status = 404 if "not found" in str(exc) else 400
            payload, status = public_error({"error": str(exc)}, status)
            return jsonify(payload), status
        return jsonify(result)

    @bp.post("/api/imports/<import_id>/retry")
    def retry_import(import_id: str):
        if not _allowed():
            return _auth_error()
        try:
            current = import_session.get_import(import_id)
            if current.get("tenant_id") != _tenant():
                return jsonify({"error": "import not found"}), 404
            if not _authorize_import(current, "write"):
                return jsonify({"error": "import not found"}), 404
            result = import_session.retry_items(import_id)
        except import_session.ImportSessionError:
            return jsonify({"error": "import not found"}), 404
        if result.get("tenant_id") != _tenant():
            return jsonify({"error": "import not found"}), 404
        return jsonify(result)

    @bp.after_request
    def mark_legacy_entries(response):
        if request.endpoint in {"imports.import_local_paths", "imports.create_import"}:
            response.headers["Deprecation"] = "true"
            response.headers["Link"] = '</api/imports/upload>; rel="successor-version"'
        return response

    return bp
