"""Read-only evidence ledger API."""

from __future__ import annotations

from flask import Blueprint, jsonify, request, session

from services.audit.ledger_store import get_ledger, list_ledgers


def build_ledger_blueprint() -> Blueprint:
    bp = Blueprint("ledger", __name__)

    def _user() -> str:
        return str(session.get("user_id") or "")

    @bp.get("/api/audit/ledgers")
    def ledger_list():
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        try:
            limit = int(request.args.get("limit") or 50)
        except ValueError:
            limit = 50
        return jsonify({"ledgers": list_ledgers(limit)})

    @bp.get("/api/audit/ledgers/<answer_id>")
    def ledger_detail(answer_id: str):
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        ledger = get_ledger(answer_id)
        if ledger is None:
            return jsonify({"error": "ledger not found"}), 404
        return jsonify(ledger)

    return bp
