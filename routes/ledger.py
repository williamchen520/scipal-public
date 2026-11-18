"""Read-only evidence ledger API."""

from __future__ import annotations

from flask import Blueprint, jsonify, request, session

from services.audit.error_lifecycle import create as create_error, get as get_error, list_errors, transition as transition_error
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
        error = create_error(
            answer_id=answer_id,
            error_type=str(body.get("action") or ""),
            target_id=str(body.get("target_id") or ""),
            note=str(body.get("note") or ""),
            actor=_user(),
            status="repaired",
            revision_answer_id=new_ledger["answer_id"],
            diff=str(body.get("diff") or body.get("note") or ""),
        )
        return jsonify({"ledger": new_ledger, "error": error}), 201

    @bp.post("/api/audit/ledgers/<answer_id>/actions")
    def ledger_action(answer_id: str):
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        if get_ledger(answer_id) is None:
            return jsonify({"error": "ledger not found"}), 404
        body = request.get_json(silent=True) or {}
        try:
            action = str(body.get("action") or "")
            target_id = str(body.get("target_id") or "")
            event = record(
                answer_id=answer_id,
                action=action,
                target_id=target_id,
                note=str(body.get("note") or ""),
                actor=_user(),
            )
            error = None
            if action in {"remove_claim", "flag_missing"}:
                error = create_error(
                    answer_id=answer_id,
                    error_type=action,
                    target_id=target_id,
                    note=str(body.get("note") or ""),
                    actor=_user(),
                )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"action": event, "error": error}), 201

    @bp.get("/api/audit/errors")
    def error_list():
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        return jsonify({"errors": list_errors()})

    @bp.post("/api/audit/errors")
    def error_create():
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        body = request.get_json(silent=True) or {}
        error = create_error(
            answer_id=str(body.get("answer_id") or ""),
            error_type=str(body.get("error_type") or "manual"),
            target_id=str(body.get("target_id") or ""),
            note=str(body.get("note") or ""),
            actor=_user(),
            severity=str(body.get("severity") or "medium"),
        )
        return jsonify(error), 201

    @bp.post("/api/audit/errors/<error_id>/transition")
    def error_transition(error_id: str):
        if not _user():
            return jsonify({"error": "authentication required"}), 401
        body = request.get_json(silent=True) or {}
        status = str(body.get("status") or "")
        revision_answer_id = str(body.get("revision_answer_id") or "")
        if status == "closed":
            current = get_error(error_id)
            revision = get_ledger(revision_answer_id)
            if current is None:
                return jsonify({"error": "error not found"}), 404
            if revision is None:
                return jsonify({"error": "revision ledger not found"}), 400
            if revision.get("parent_answer_id") != current.get("answer_id"):
                return jsonify({"error": "revision does not belong to this error"}), 400
        try:
            event = transition_error(
                error_id,
                status,
                note=str(body.get("note") or ""),
                actor=_user(),
                revision_answer_id=revision_answer_id,
                verification_ok=bool(body.get("verification_ok")),
                diff=str(body.get("diff") or ""),
            )
        except KeyError:
            return jsonify({"error": "error not found"}), 404
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(event)

    return bp
