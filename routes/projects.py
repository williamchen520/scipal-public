"""Project API scoped to the active workspace."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from io import BytesIO

from flask import Blueprint, jsonify, request, send_file, session

from services.projects import pg_service as project_pg
from services.tenancy import get_membership
from services.tenancy.permissions import audit
from services.tenancy.web import resolve_workspace
from services.security.human_action import require_human_action
from services.security.object_acl import ObjectRef, authorize_object, visible_rows
from services.security.principal import current
from services.db.pg_pool import core_connection
from services.db.tenant_pilot import set_search_path


def build_projects_blueprint(
    *,
    db_path: str | Path,
    log: Any = None,
    backend: Any = None,
    quota_reader: Callable[[str], dict[str, Any]] | None = None,
) -> Blueprint:
    bp = Blueprint("projects", __name__)
    db = str(db_path)
    service = backend or project_pg

    def context():
        user_id = session.get("user_id")
        if not user_id:
            return None, None
        return user_id, resolve_workspace(db_path=db)

    def _include_quota() -> bool:
        return str(request.args.get("include_quota") or "").strip().lower() in {
            "1", "true", "yes", "on",
        }

    def _quota(project_id: str) -> dict[str, Any]:
        if quota_reader is None:
            return {"available": False}
        try:
            return quota_reader(project_id)
        except Exception:  # noqa: BLE001 - quota read must not break project reads
            if log is not None:
                log.exception("project quota snapshot failed for %s", project_id)
            return {"available": False}

    @bp.get("/api/projects")
    def projects_list():
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        rows = service.list_projects(workspace_id, user_id)
        rows = visible_rows(
            current(),
            rows,
            resource_type="project",
            owner_key="owner_user_id",
            default_visibility="workspace",
        )
        if quota_reader is not None and _include_quota():
            for row in rows:
                row["quota"] = _quota(str(row.get("project_id") or ""))
        return jsonify({"projects": rows})

    @bp.post("/api/projects")
    def projects_create():
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        body = request.get_json(silent=True) or {}
        try:
            project = service.create_project(
                workspace_id,
                user_id,
                str(body.get("name") or ""),
                str(body.get("description") or ""),
                status=str(body.get("status") or "active"),
            )
        except PermissionError:
            return jsonify({"error": "workspace access denied"}), 403
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(project), 201

    @bp.get("/api/projects/<project_id>")
    def projects_detail(project_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        project = service.get_project(project_id, workspace_id, user_id)
        if not project:
            return jsonify({"error": "Project not found"}), 404
        if current() is not None and not authorize_object(
            current(),
            "read",
            ObjectRef(
                "project",
                project_id,
                str(project.get("workspace_id") or workspace_id),
                str(project.get("owner_user_id") or ""),
                "workspace",
            ),
        ).allowed:
            return jsonify({"error": "Project not found"}), 404
        membership = get_membership(workspace_id, user_id, db_path=db)
        if membership and membership.role == "pi":
            audit(workspace_id, user_id, "pi.read", target=project_id, db_path=db)
        if quota_reader is not None and _include_quota():
            project["quota"] = _quota(project_id)
        return jsonify(project)

    @bp.post("/api/projects/<project_id>/copy")
    def projects_copy(project_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        project = service.copy_project(project_id, workspace_id, user_id)
        if not project:
            return jsonify({"error": "Project not found or copy denied"}), 404
        return jsonify(project), 201

    @bp.put("/api/projects/<project_id>")
    def projects_update(project_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        body = request.get_json(silent=True) or {}
        try:
            project = service.update_project(
                project_id,
                workspace_id,
                user_id,
                name=body.get("name"),
                description=body.get("description"),
                status=body.get("status"),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if not project:
            return jsonify({"error": "Project not found"}), 404
        return jsonify(project)

    @bp.post("/api/projects/<project_id>/members")
    def projects_add_member(project_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        body = request.get_json(silent=True) or {}
        try:
            member = service.add_member(
                project_id,
                workspace_id,
                user_id,
                str(body.get("user_id") or ""),
                str(body.get("role") or "member"),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if not member:
            return jsonify({"error": "Project not found or permission denied"}), 404
        return jsonify(member), 201



    @bp.delete("/api/projects/<project_id>/members/<user_id>")
    def projects_remove_member(project_id: str, user_id: str):
        user_id_actor, workspace_id = context()
        if not user_id_actor:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        try:
            member = service.remove_member(project_id, workspace_id, user_id_actor, user_id)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if not member:
            return jsonify({"error": "Project not found or permission denied"}), 404
        return jsonify(member)

    LINK_TABLES = {
        "claim": ("project_claims", "claim_id", "claims.claim_cards"),
        "review": ("project_reviews", "review_id", "reviews"),
        "artifact": ("project_artifacts", "artifact_id", "publication.artifact_manifest"),
    }

    def _project(project_id: str, user_id: str, workspace_id: str):
        project = service.get_project(project_id, workspace_id, user_id)
        if project is None or current() is None:
            return project
        return project if authorize_object(
            current(),
            "read",
            ObjectRef(
                "project",
                project_id,
                str(project.get("workspace_id") or workspace_id),
                str(project.get("owner_user_id") or ""),
                "workspace",
            ),
        ).allowed else None

    @bp.get("/api/projects/<project_id>/links")
    def project_links(project_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        if not _project(project_id, user_id, workspace_id):
            return jsonify({"error": "Project not found"}), 404
        with core_connection() as pg:
            set_search_path(pg, "claims")
            claims = [dict(row) for row in pg.execute(
                "SELECT pc.claim_id,c.title,c.status,c.scope,pc.linked_at FROM project_claims pc "
                "LEFT JOIN claims.claim_cards c ON c.claim_id=pc.claim_id "
                "WHERE pc.project_id=%s ORDER BY pc.linked_at DESC",
                (project_id,),
            ).fetchall()]
            reviews = [dict(row) for row in pg.execute(
                "SELECT pr.review_id,r.topic,r.created_at,pr.linked_at FROM project_reviews pr "
                "LEFT JOIN reviews r ON r.review_id=pr.review_id "
                "WHERE pr.project_id=%s ORDER BY pr.linked_at DESC",
                (project_id,),
            ).fetchall()]
            artifacts = [dict(row) for row in pg.execute(
                "SELECT pa.artifact_id,a.artifact_class,a.state,a.scope,pa.linked_at FROM project_artifacts pa "
                "LEFT JOIN publication.artifact_manifest a ON a.artifact_id=pa.artifact_id "
                "WHERE pa.project_id=%s ORDER BY pa.linked_at DESC",
                (project_id,),
            ).fetchall()]
        return jsonify({"ok": True, "links": {"claims": claims, "reviews": reviews, "artifacts": artifacts}})

    @bp.post("/api/projects/<project_id>/links")
    def project_link_create(project_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        if not _project(project_id, user_id, workspace_id):
            return jsonify({"error": "Project not found"}), 404
        body = request.get_json(silent=True) or {}
        kind = str(body.get("kind") or "")
        target_id = str(body.get("target_id") or "")
        spec = LINK_TABLES.get(kind)
        if not spec:
            return jsonify({"error": "kind must be claim/review/artifact"}), 400
        table, column, target_table = spec
        if not target_id:
            return jsonify({"error": "target_id is required"}), 400
        with core_connection() as pg:
            if kind == "claim":
                set_search_path(pg, "claims")
            found = pg.execute(
                f"SELECT 1 FROM {target_table} WHERE {column}=%s AND workspace_id=%s",
                (target_id, workspace_id),
            ).fetchone()
            if not found:
                return jsonify({"error": f"{kind} not found in workspace"}), 404
            pg.execute(
                f"INSERT INTO {table} (project_id,{column},workspace_id,linked_by) "
                "VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (project_id, target_id, workspace_id, user_id),
            )
            pg.commit()
        return jsonify({"ok": True, "kind": kind, "target_id": target_id}), 201

    @bp.delete("/api/projects/<project_id>/links/<kind>/<target_id>")
    def project_link_delete(project_id: str, kind: str, target_id: str):
        require_human_action()
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        if not _project(project_id, user_id, workspace_id):
            return jsonify({"error": "Project not found"}), 404
        spec = LINK_TABLES.get(kind)
        if not spec:
            return jsonify({"error": "kind must be claim/review/artifact"}), 400
        table, column, _ = spec
        with core_connection() as pg:
            pg.execute(
                f"DELETE FROM {table} WHERE project_id=%s AND {column}=%s AND workspace_id=%s",
                (project_id, target_id, workspace_id),
            )
            pg.commit()
        return jsonify({"ok": True})


    @bp.get("/api/projects/<project_id>/export.xlsx")
    def project_export_xlsx(project_id: str):
        from openpyxl import Workbook
        from services.review.tickets import list_tickets

        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        project = _project(project_id, user_id, workspace_id)
        if not project:
            return jsonify({"error": "Project not found"}), 404

        with core_connection() as pg:
            set_search_path(pg, "claims")
            claims = [dict(row) for row in pg.execute(
                "SELECT pc.claim_id,c.title,c.status,c.scope FROM project_claims pc "
                "LEFT JOIN claims.claim_cards c ON c.claim_id=pc.claim_id WHERE pc.project_id=%s",
                (project_id,),
            ).fetchall()]
            reviews = [dict(row) for row in pg.execute(
                "SELECT pr.review_id,r.topic,r.created_at FROM project_reviews pr "
                "LEFT JOIN reviews r ON r.review_id=pr.review_id WHERE pr.project_id=%s",
                (project_id,),
            ).fetchall()]
            artifacts = [dict(row) for row in pg.execute(
                "SELECT pa.artifact_id,a.artifact_class,a.state,a.scope,a.content_hash "
                "FROM project_artifacts pa LEFT JOIN publication.artifact_manifest a ON a.artifact_id=pa.artifact_id "
                "WHERE pa.project_id=%s",
                (project_id,),
            ).fetchall()]
            experiments = [dict(row) for row in pg.execute(
                "SELECT experiment_id,title,status,current_revision FROM experiments "
                "WHERE project_id=%s ORDER BY updated_at DESC",
                (project_id,),
            ).fetchall()]

        claim_ids = {str(row.get("claim_id")) for row in claims}
        h5 = []
        for ticket in list_tickets(limit=500):
            if str(ticket.get("claim_id")) not in claim_ids:
                continue
            raw = str(ticket.get("created_at") or "").replace("Z", "+00:00")
            age = None
            try:
                from datetime import datetime, timezone
                created = datetime.fromisoformat(raw)
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                age = round((datetime.now(timezone.utc) - created).total_seconds() / 3600, 1)
            except ValueError:
                pass
            h5.append({
                "claim_id": ticket.get("claim_id"),
                "state": ticket.get("state"),
                "age_hours": age,
                "overdue": bool(ticket.get("state") in {"pending", "reviewing"} and age is not None and age >= 24),
            })

        wb = Workbook()
        ws = wb.active
        ws.title = "Summary"
        ws.append(["field", "value"])
        for key, value in [
            ("project_id", project_id), ("name", project.get("name")),
            ("workspace_id", workspace_id), ("status", project.get("status")),
            ("experiments", len(experiments)), ("claims", len(claims)),
            ("reviews", len(reviews)), ("artifacts", len(artifacts)),
            ("h5_tickets", len(h5)), ("h5_overdue", sum(1 for x in h5 if x["overdue"])),
        ]:
            ws.append([key, value])

        for title, headers, rows in [
            ("Experiments", ["experiment_id", "title", "status", "current_revision"], experiments),
            ("Claims", ["claim_id", "title", "status", "scope"], claims),
            ("Reviews", ["review_id", "topic", "created_at"], reviews),
            ("Artifacts", ["artifact_id", "artifact_class", "state", "scope", "content_hash"], artifacts),
            ("H5", ["claim_id", "state", "age_hours", "overdue"], h5),
        ]:
            sheet = wb.create_sheet(title)
            sheet.append(headers)
            for row in rows:
                sheet.append([row.get(h) for h in headers])

        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"project-{project_id}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


    @bp.get("/api/projects/<project_id>/audit")
    def project_audit(project_id: str):
        user_id, workspace_id = context()
        if not user_id:
            return jsonify({"error": "authentication required"}), 401
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 403
        if not _project(project_id, user_id, workspace_id):
            return jsonify({"error": "Project not found"}), 404
        with core_connection() as pg:
            rows = [dict(row) for row in pg.execute(
                "SELECT id,actor_user_id,action,target,detail,created_at FROM public.tenancy_audit "
                "WHERE workspace_id=%s AND target=%s ORDER BY created_at DESC, id DESC LIMIT 100",
                (workspace_id, project_id),
            ).fetchall()]
        return jsonify({"ok": True, "events": rows})

    return bp
