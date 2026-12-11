"""Read-only audit event queries."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, request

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
        events = paper_store.audit_query(
            workspace_id,
            actor=str(request.args.get("actor") or ""),
            action=str(request.args.get("action") or ""),
            since=since,
            until=until,
            limit=int(request.args.get("limit") or 50),
        )
        return jsonify({"count": len(events), "events": events})

    return bp
