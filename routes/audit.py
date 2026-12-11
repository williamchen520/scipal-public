"""Read-only audit event queries."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import csv
import io
from pathlib import Path
from typing import Any

from flask import Blueprint, Response, jsonify, request

from services.papers.paper_store import PaperStore
from services.tenancy.web import resolve_workspace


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

    @bp.get("/audit")
    def list_audit():
        workspace_id = resolve_workspace(db_path=db_path)
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 401
        try:
            since = _bound(str(request.args.get("since") or ""), end=False)
            until = _bound(str(request.args.get("until") or ""), end=True)
        except ValueError:
            return jsonify({"error": "invalid since/until; use ISO date"}), 400
        limit = max(1, min(int(request.args.get("limit") or 50), 200))
        offset = max(0, int(request.args.get("offset") or 0))
        filters = {
            "actor": str(request.args.get("actor") or ""),
            "action": str(request.args.get("action") or ""),
            "since": since,
            "until": until,
        }
        is_csv = str(request.args.get("format") or "") == "csv"
        events = (
            paper_store.audit_export(workspace_id, **filters)
            if is_csv
            else paper_store.audit_query(workspace_id, **filters, limit=limit, offset=offset)
        )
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
        return jsonify({"count": len(events), "offset": offset, "events": events})

    return bp
