"""Read-only audit event queries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, request

from services.papers.paper_store import PaperStore
from services.tenancy.web import resolve_workspace


def build_audit_blueprint(*, db_path: Path, store: Any = None) -> Blueprint:
    bp = Blueprint("audit", __name__, url_prefix="/api")
    paper_store = store or PaperStore(db_path)

    @bp.get("/audit")
    def list_audit():
        workspace_id = resolve_workspace(db_path=db_path)
        if not workspace_id:
            return jsonify({"error": "workspace access denied"}), 401
        events = paper_store.audit_query(
            workspace_id,
            actor=str(request.args.get("actor") or ""),
            action=str(request.args.get("action") or ""),
            limit=int(request.args.get("limit") or 50),
        )
        return jsonify({"count": len(events), "events": events})

    return bp
