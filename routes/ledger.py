"""Read-only evidence ledger API."""

from __future__ import annotations

from flask import Blueprint, jsonify, request, session

from services.audit.ledger_revision import revise
from services.audit.ledger_store import get_ledger, list_ledgers, save
from services.audit.review_actions import list_actions, record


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

    @bp.get("/api/audit/ledgers/<answer_id>/actions")
    def ledger_actions(answer_id: str):
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        return jsonify({"actions": list_actions(answer_id)})

    @bp.post("/api/audit/ledgers/<answer_id>/revisions")
    def ledger_revision(answer_id: str):
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        ledger = get_ledger(answer_id)
        if ledger is None:
            return jsonify({"error": "ledger not found"}), 404
        body = request.get_json(silent=True) or {}
        try:
            new_ledger = revise(
                ledger,
                action=str(body.get("action") or ""),
                target_id=str(body.get("target_id") or ""),
                note=str(body.get("note") or ""),
                evidence=body.get("evidence"),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        save(new_ledger)
        return jsonify(new_ledger), 201

    @bp.post("/api/audit/ledgers/<answer_id>/actions")
    def ledger_action(answer_id: str):
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        if get_ledger(answer_id) is None:
            return jsonify({"error": "ledger not found"}), 404
        body = request.get_json(silent=True) or {}
        try:
            event = record(
                answer_id=answer_id,
                action=str(body.get("action") or ""),
                target_id=str(body.get("target_id") or ""),
                note=str(body.get("note") or ""),
                actor=_user(),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(event), 201

    return bp
