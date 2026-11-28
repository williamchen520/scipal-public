"""Draft staging and proposal submit API (stage 2)."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from services.security.human_action import require_human_action


def build_proposals_blueprint() -> Blueprint:
    bp = Blueprint("proposal_review", __name__, url_prefix="/api/claim-proposals")

    @bp.get("")
    def list_proposals_route():
        from services.projections.proposals import list_proposals

        state = str(request.args.get("state") or "pending_review")
        limit = request.args.get("limit", 200, type=int)
        return jsonify({"ok": True, "state": state, "proposals": list_proposals(state=state, limit=limit)})

    @bp.post("/drafts")
    def create_draft_route():
        require_human_action()
        from services.proposals.drafts import create_draft

        data = request.get_json(silent=True) or {}
        try:
            result = create_draft(
                claim_id=str(data.get("claim_id") or ""),
                title=str(data.get("title") or ""),
                claim_text=str(data.get("claim_text") or ""),
                claim_type=str(data.get("claim_type") or "other"),
                evidence_root_id=str(data.get("evidence_root_id") or ""),
                evidence_tree=data.get("evidence_tree") or {},
                origin=str(data.get("origin") or "initial"),
                root_proposal_id=data.get("root_proposal_id"),
                parent_proposal_id=data.get("parent_proposal_id"),
                actor=str(data.get("actor") or "human"),
            )
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({"ok": True, "draft": result}), 201

    @bp.post("/drafts/<draft_id>/submit")
    def submit_draft_route(draft_id: str):
        require_human_action()
        from services.proposals.drafts import submit_draft

        try:
            result = submit_draft(draft_id, actor=str((request.get_json(silent=True) or {}).get("actor") or "human"))
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({"ok": True, **result}), 200

    @bp.post("/batch-review")
    def batch_review_route():
        require_human_action()
        from services.proposals.review import review_batch

        data = request.get_json(silent=True) or {}
        try:
            result = review_batch(
                batch_op_id=str(data.get("batch_op_id") or ""),
                action=str(data.get("action") or ""),
                items=data.get("items") if isinstance(data.get("items"), list) else [],
                actor=str(data.get("actor") or "human"),
            )
        except ValueError as exc:
            code = 409 if str(exc) == "IDEMPOTENCY_MISMATCH" else 400
            return jsonify({"ok": False, "error": str(exc)}), code
        return jsonify({"ok": True, **result}), 200

    return bp
