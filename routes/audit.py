"""Read-only audit event queries."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import base64
import csv
import io
import json
from pathlib import Path
from typing import Any

from flask import Blueprint, Response, jsonify, request, session

from services.papers.paper_store import PaperStore
from services.security.principal import current as current_principal
from services.tenancy import get_membership
from services.tenancy.web import resolve_workspace

AUDIT_ADMIN_ROLES = frozenset({"owner", "pi"})


def _audit_identity(workspace_id: str, db_path: Path) -> tuple[str | None, bool] | None:
    principal = current_principal()
    user_id = session.get("user_id") or (principal.user_id if principal else None)
    if not user_id:
        # Auth-disabled local mode keeps the pre-existing single-user behavior.
        return None, True
    membership = get_membership(workspace_id, user_id, db_path=db_path)
    if membership is None:
        return None
    return user_id, membership.role in AUDIT_ADMIN_ROLES


def build_audit_blueprint(*, db_path: Path, store: Any = None) -> Blueprint:
    bp = Blueprint("audit", __name__, url_prefix="/api")
    paper_store = store or PaperStore(db_path)

    def _bound(value: str, *, end: bool) -> str:
        raw = (value or "").strip()
        if not raw:
            return ""
        if len(raw) == 10:
            day = date.fromisoformat(raw)
            moment = datetime.combine(day, time.max if end else time.min)
        else:
            moment = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if end and moment.time() == time.min:
            moment = moment + timedelta(days=1)
        return moment.isoformat()

    def _encode_cursor(event: dict) -> str:
        raw = json.dumps(
            {"created_at": str(event.get("created_at", "")), "event_id": str(event.get("event_id", ""))},
            separators=(",", ":"),
        ).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii")

    def _decode_cursor(value: str) -> tuple[str, str]:
        if not value:
            return "", ""
        try:
            data = json.loads(base64.urlsafe_b64decode(value.encode("ascii")).decode("utf-8"))
            return str(data["created_at"]), str(data["event_id"])
        except Exception as exc:  # noqa: BLE001 - invalid client cursor
            raise ValueError("invalid cursor") from exc

    @bp.get("/audit")
    def list_audit():
        workspace_id = resolve_workspace(db_path=db_path)
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 401
        identity = _audit_identity(workspace_id, Path(db_path))
        if identity is None:
            return jsonify({"error": "audit access denied"}), 403
        user_id, can_view_workspace = identity
        try:
            since = _bound(str(request.args.get("since") or ""), end=False)
            until = _bound(str(request.args.get("until") or ""), end=True)
        except ValueError:
            return jsonify({"error": "invalid since/until; use ISO date"}), 400
        limit = max(1, min(int(request.args.get("limit") or 50), 200))
        try:
            cursor_created, cursor_id = _decode_cursor(str(request.args.get("cursor") or ""))
        except ValueError:
            return jsonify({"error": "invalid cursor"}), 400
        requested_actor = str(request.args.get("actor") or "")
        if not can_view_workspace:
            if requested_actor and requested_actor != user_id:
                return jsonify({"error": "audit scope denied"}), 403
            requested_actor = user_id or ""
        filters = {
            "actor": requested_actor,
            "action": str(request.args.get("action") or ""),
            "since": since,
            "until": until,
            "aggregate_type": str(request.args.get("aggregate_type") or "paper"),
        }
        output_format = str(request.args.get("format") or "")
        is_csv = output_format == "csv"
        if output_format == "stats":
            return jsonify(paper_store.audit_stats(workspace_id, **filters))
        next_cursor = ""
        if is_csv:
            events = paper_store.audit_export(workspace_id, **filters)
        else:
            events, has_more = paper_store.audit_page(
                workspace_id,
                **filters,
                cursor_created=cursor_created,
                cursor_id=cursor_id,
                limit=limit,
            )
            if has_more and events:
                next_cursor = _encode_cursor(events[-1])
        if is_csv:
            buffer = io.StringIO()
            writer = csv.writer(buffer)
            writer.writerow(["event_id", "aggregate_id", "action", "result", "actor_id", "created_at", "before_json", "after_json"])
            for event in events:
                writer.writerow([
                    event.get("event_id", ""),
                    event.get("aggregate_id", ""),
                    event.get("action", ""),
                    event.get("result", ""),
                    event.get("actor_id", ""),
                    event.get("created_at", ""),
                    event.get("before_json", ""),
                    event.get("after_json", ""),
                ])
            headers = {"Content-Disposition": "attachment; filename=scipal-audit.csv"}
            if len(events) >= 10000:
                headers["X-SciPal-Audit-Truncated"] = "10000"
            return Response(buffer.getvalue(), mimetype="text/csv", headers=headers)
        return jsonify({"count": len(events), "next_cursor": next_cursor, "events": events})

    return bp
