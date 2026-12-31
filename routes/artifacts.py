"""Read-only artifact API for manifest and payload queries."""
from __future__ import annotations

from io import BytesIO

from flask import Blueprint, Response, jsonify, request, send_file

from contracts.public_error import public_error
from services.artifacts.manifest import (
    add_revision, append_event, content_hash, create_manifest, get_manifest, list_events,
    list_manifests, list_revisions, promote, set_content_hash, set_scope, set_storage_ref,
)
from services.artifacts.publication import publication_record
from services.security.object_acl import ObjectRef, authorize_object
from services.security.human_action import require_human_action, require_human_approval
from services.security.principal import actor_for_write, current
from services.artifacts.store import get as get_payload, get_revision, put as put_payload, put_revision, replace as replace_payload


def _error(message: str, code: int = 400):
    payload, status = public_error({"ok": False, "error": message}, code)
    return jsonify(payload), status


def _release_required(artifact_id: str):
    from services.artifacts.release import release_status

    try:
        released = bool(release_status(artifact_id).get("released"))
    except ValueError:
        released = False
    if not released:
        return _error("release approval is required", 409)
    return None


def build_artifacts_blueprint() -> Blueprint:
    bp = Blueprint("artifacts", __name__, url_prefix="/api/artifacts")

    def _principal():
        return current()

    def _actor() -> str:
        return actor_for_write("human")

    def _owned(row: dict) -> bool:
        principal = _principal()
        if principal is None:
            return True
        return authorize_object(
            principal,
            "read",
            ObjectRef(
                "artifact",
                str(row.get("artifact_id") or ""),
                str(row.get("workspace_id") or ""),
                str(row.get("owner_id") or ""),
                str(row.get("visibility") or "private"),
            ),
        ).allowed

    @bp.before_request
    def _artifact_owner():
        artifact_id = (request.view_args or {}).get("artifact_id")
        if not artifact_id:
            return None
        row = get_manifest(str(artifact_id))
        if not row or not _owned(row):
            return _error("artifact not found", 404)
        return None

    @bp.get("")
    def list_artifacts():
        principal = _principal()
        return jsonify({
            "ok": True,
            "artifacts": list_manifests(
                owner_id=principal.user_id if principal is not None else request.args.get("owner", ""),
                workspace_id=principal.workspace_id if principal is not None else "",
                state=request.args.get("state", ""),
                limit=request.args.get("limit", 100, type=int),
            ),
        })

    @bp.post("")
    def create_artifact():
        require_human_action()
        data = request.get_json(silent=True) or {}
        content = str(data.get("content") or "")
        if not content.strip():
            return _error("content is required")
        artifact_class = str(data.get("artifact_class") or "other")
        storage_mode = str(data.get("storage_mode") or "classified")
        scope = str(data.get("scope") or "working")
        media_type = str(data.get("media_type") or "application/json")
        claims = data.get("source_claim_ids") or []
        if not isinstance(claims, list):
            return _error("source_claim_ids must be a list")
        try:
            workspace_id = _principal().workspace_id if _principal() is not None else request.args.get("workspace_id", "ws_default")
            manifest = create_manifest(
                artifact_class=artifact_class,
                content_hash=content_hash(content),
                storage_mode=storage_mode,
                state="draft",
                scope=scope,
                source_claim_ids=[str(item) for item in claims],
                owner_id=_actor(),
                workspace_id=workspace_id,
            )
            put_payload(manifest["artifact_id"], content, media_type, workspace_id)
            manifest = set_storage_ref(
                manifest["artifact_id"], f"artifact://{manifest['artifact_id']}"
            )
            append_event(manifest["artifact_id"], "created", _actor(), "artifact center create")
        except Exception as exc:  # noqa: BLE001
            return _error(str(exc), 400)
        return jsonify({"ok": True, "artifact": manifest}), 201

    @bp.get("/<artifact_id>")
    def get_artifact(artifact_id: str):
        row = get_manifest(artifact_id)
        if not row:
            return _error("artifact not found", 404)
        return jsonify({"ok": True, "artifact": row})

    @bp.get("/<artifact_id>/projection")
    def artifact_projection(artifact_id: str):
        from services.projections.artifacts import artifact_detail

        data = artifact_detail(artifact_id)
        if not data:
            return _error("artifact not found", 404)
        return jsonify({"ok": True, **data})

    @bp.post("/<artifact_id>/scope")
    def set_artifact_scope(artifact_id: str):
        row = get_manifest(artifact_id)
        if not row:
            return _error("artifact not found", 404)
        data = request.get_json(silent=True) or {}
        scope = str(data.get("scope") or "")
        require_human_approval(
            action="artifact.scope",
            target_type="artifact",
            target_id=artifact_id,
            target_digest=str(row.get("content_hash") or ""),
            scope=scope,
        )
        try:
            row = set_scope(
                artifact_id,
                scope,
                actor=_actor(),
            )
        except Exception as exc:  # noqa: BLE001
            return _error(str(exc), 409 if "artifact not found" in str(exc) else 400)
        return jsonify({"ok": True, "artifact": row})

    @bp.post("/<artifact_id>/promote")
    def promote_artifact(artifact_id: str):
        row = get_manifest(artifact_id)
        if not row:
            return _error("artifact not found", 404)
        data = request.get_json(silent=True) or {}
        mode = str(data.get("storage_mode") or "classified")
        claims = data.get("source_claim_ids") or []
        if not isinstance(claims, list):
            return _error("source_claim_ids must be a list")
        require_human_approval(
            action="artifact.promote",
            target_type="artifact",
            target_id=artifact_id,
            target_digest=str(row.get("content_hash") or ""),
            scope=mode,
        )
        try:
            row = promote(
                artifact_id,
                storage_mode=mode,
                source_claim_ids=[str(item) for item in claims],
                actor=_actor(),
            )
        except Exception as exc:  # noqa: BLE001
            return _error(str(exc), 409 if "artifact not found" in str(exc) else 400)
        return jsonify({"ok": True, "artifact": row})

    @bp.get("/<artifact_id>/revisions")
    def artifact_revisions(artifact_id: str):
        if not get_manifest(artifact_id):
            return _error("artifact not found", 404)
        return jsonify({"ok": True, "revisions": list_revisions(artifact_id)})

    @bp.post("/<artifact_id>/revisions")
    def artifact_revision_create(artifact_id: str):
        require_human_action()
        if not get_manifest(artifact_id):
            return _error("artifact not found", 404)
        data = request.get_json(silent=True) or {}
        content = str(data.get("content") or "")
        if not content.strip():
            return _error("content is required")
        media_type = str(data.get("media_type") or "application/json")
        actor = _actor()
        note = str(data.get("note") or "")
        revisions = list_revisions(artifact_id)
        revision = max((int(item["revision"]) for item in revisions), default=0) + 1
        try:
            payload = put_revision(artifact_id, revision, content, media_type)
            row = add_revision(
                artifact_id, revision, payload["sha256"], payload["size_bytes"], media_type, actor, note
            )
            append_event(artifact_id, f"revision:{revision}", actor, "revision snapshot")
        except Exception as exc:  # noqa: BLE001
            return _error(str(exc), 400)
        return jsonify({"ok": True, "revision": row, "sha256": payload["sha256"]}), 201

    @bp.get("/<artifact_id>/revisions/<int:revision>/payload")
    def artifact_revision_payload(artifact_id: str, revision: int):
        if not get_manifest(artifact_id):
            return _error("artifact not found", 404)
        payload = get_revision(artifact_id, revision)
        if not payload:
            return _error("revision payload not found", 404)
        return Response(
            payload["content"],
            mimetype="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{artifact_id}-r{revision}"'},
        )

    @bp.post("/<artifact_id>/revisions/<int:revision>/restore")
    def artifact_revision_restore(artifact_id: str, revision: int):
        require_human_action()
        if not get_manifest(artifact_id):
            return _error("artifact not found", 404)
        payload = get_revision(artifact_id, revision)
        if not payload:
            return _error("revision payload not found", 404)
        actor = _actor()
        try:
            manifest = get_manifest(artifact_id) or {}
            result = replace_payload(
                artifact_id, payload["content"], "application/octet-stream",
                str(manifest.get("workspace_id") or ""),
            )
            manifest = set_content_hash(artifact_id, result["sha256"])
            append_event(artifact_id, f"restore:r{revision}", actor, "revision restored to current payload")
        except Exception as exc:  # noqa: BLE001
            return _error(str(exc), 400)
        return jsonify({"ok": True, "artifact": manifest, "restored_revision": revision})

    @bp.get("/<artifact_id>/events")
    def artifact_events(artifact_id: str):
        if not get_manifest(artifact_id):
            return _error("artifact not found", 404)
        return jsonify({"ok": True, "events": list_events(artifact_id)})

    @bp.get("/<artifact_id>/export")
    def export_artifact(artifact_id: str):
        try:
            record = publication_record(artifact_id)
        except Exception as exc:  # noqa: BLE001
            return _error(str(exc), 404 if "not found" in str(exc) else 400)
        if not record["ok"]:
            return jsonify({"ok": False, "publication": record}), 409
        return jsonify({"ok": True, "publication": record})


    @bp.get("/<artifact_id>/pdf")
    def artifact_pdf(artifact_id: str):
        from services.artifacts.pdf import render_artifact_pdf
        from services.artifacts.publication import publication_record
        from services.security.signed_url import verify_path

        path = f"/api/artifacts/{artifact_id}/pdf"
        token = request.args.get("token")
        if token and not verify_path(path, token, request.args.get("expires")):
            return _error("invalid or expired token", 403)
        row = get_manifest(artifact_id)
        if not row or not _owned(row):
            return _error("artifact not found", 404)
        try:
            publication = publication_record(artifact_id)
        except Exception as exc:  # noqa: BLE001
            return _error(str(exc), 409)
        if not publication.get("ok"):
            return jsonify({"ok": False, "error": "publication gate is not PASS", "publication": publication}), 409
        blocked = _release_required(artifact_id)
        if blocked:
            return blocked
        try:
            data = render_artifact_pdf(artifact_id)
        except Exception as exc:  # noqa: BLE001
            return _error(str(exc), 400)
        return send_file(
            BytesIO(data),
            as_attachment=True,
            download_name=f"{artifact_id}.pdf",
            mimetype="application/pdf",
        )

    @bp.get("/<artifact_id>/markdown")
    def artifact_markdown(artifact_id: str):
        from services.artifacts.renditions import render_markdown

        if not get_manifest(artifact_id):
            return _error("artifact not found", 404)
        blocked = _release_required(artifact_id)
        if blocked:
            return blocked
        try:
            text = render_markdown(artifact_id)
        except ValueError as exc:
            return _error(str(exc), 409 if "publication gate" in str(exc) else 400)
        return Response(text, mimetype="text/markdown; charset=utf-8")

    @bp.get("/<artifact_id>/docx")
    def artifact_docx(artifact_id: str):
        from services.artifacts.renditions import render_docx

        if not get_manifest(artifact_id):
            return _error("artifact not found", 404)
        blocked = _release_required(artifact_id)
        if blocked:
            return blocked
        try:
            data = render_docx(artifact_id)
        except ValueError as exc:
            return _error(str(exc), 409 if "publication gate" in str(exc) else 400)
        return send_file(
            BytesIO(data),
            as_attachment=True,
            download_name=f"{artifact_id}.docx",
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    @bp.get("/<artifact_id>/kb")
    def artifact_kb(artifact_id: str):
        from services.artifacts.kb_bundle import build_kb_bundle

        if not get_manifest(artifact_id):
            return _error("artifact not found", 404)
        blocked = _release_required(artifact_id)
        if blocked:
            return blocked
        try:
            data = build_kb_bundle(artifact_id)
        except ValueError as exc:
            return _error(str(exc), 409 if "publication gate" in str(exc) else 400)
        return send_file(
            BytesIO(data),
            as_attachment=True,
            download_name=f"{artifact_id}-kb.zip",
            mimetype="application/zip",
        )

    @bp.post("/<artifact_id>/release")
    def artifact_release(artifact_id: str):
        require_human_action()
        from services.artifacts.release import approve_release

        data = request.get_json(silent=True) or {}
        try:
            detail = approve_release(
                artifact_id,
                target=str(data.get("target") or "external"),
                note=str(data.get("note") or ""),
                actor=_actor(),
            )
        except ValueError as exc:
            return _error(str(exc), 409 if "publication gate" in str(exc) else 400)
        return jsonify({"ok": True, "release": detail}), 201

    @bp.get("/<artifact_id>/release")
    def artifact_release_status(artifact_id: str):
        from services.artifacts.release import release_status

        try:
            return jsonify({"ok": True, **release_status(artifact_id)})
        except ValueError as exc:
            return _error(str(exc), 404)

    @bp.get("/<artifact_id>/payload")
    def get_artifact_payload(artifact_id: str):
        row = get_manifest(artifact_id)
        if not row:
            return _error("artifact not found", 404)
        if not str(row.get("storage_ref") or "").startswith("artifact://"):
            return _error("artifact has no stored payload", 409)
        payload = get_payload(artifact_id)
        if not payload:
            return _error("payload not found", 404)
        return Response(
            payload["content"],
            mimetype=payload["media_type"],
            headers={"Content-Disposition": f'attachment; filename="{artifact_id}"'},
        )

    return bp
