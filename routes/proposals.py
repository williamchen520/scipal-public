"""Draft staging and proposal submit API (stage 2)."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from contracts.public_error import public_error
from services.security.human_action import require_human_action
from services.security.principal import actor_for_write, current


def build_proposals_blueprint() -> Blueprint:
    bp = Blueprint("proposal_review", __name__, url_prefix="/api/claim-proposals")

    def workspace_id() -> str:
        principal = current()
        if principal is not None and principal.workspace_id:
            return principal.workspace_id
        return str(request.headers.get("X-SCIPAL-Workspace-Id") or "ws_default")

    @bp.get("")
    def list_proposals_route():
        from services.projections.proposals import list_proposals

        state = str(request.args.get("state") or "pending_review")
        limit = request.args.get("limit", 200, type=int)
        return jsonify({"ok": True, "state": state, "proposals": list_proposals(state=state, limit=limit)})

    @bp.post("/drafts")
    def create_draft_route():
        require_human_action()
        from services.db.idempotency import (
            SCOPE_PROPOSAL_DRAFT,
            IdempotencyConflict,
            IdempotencyInProgress,
            begin,
            complete,
            fail,
            request_hash,
        )
        from services.proposals.drafts import create_draft

        data = request.get_json(silent=True) or {}
        idem_key = str(request.headers.get("Idempotency-Key") or data.get("idempotency_key") or "").strip()
        if idem_key:
            digest = request_hash({k: v for k, v in data.items() if k != "idempotency_key"})
            try:
                replay = begin(scope=SCOPE_PROPOSAL_DRAFT, key=idem_key, digest=digest)
            except IdempotencyConflict as exc:
                return jsonify({"ok": False, "error": str(exc)}), 409
            except IdempotencyInProgress as exc:
                return jsonify({"ok": False, "error": str(exc)}), 409
            if replay is not None:
                return jsonify(replay), 201
        else:
            digest = ""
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
                actor=actor_for_write("human"),
                workspace_id=workspace_id(),
            )
        except ValueError as exc:
            if idem_key:
                fail(scope=SCOPE_PROPOSAL_DRAFT, key=idem_key)
            return jsonify({"ok": False, "error": str(exc)}), 400
        response = {"ok": True, "draft": result}
        if idem_key:
            complete(scope=SCOPE_PROPOSAL_DRAFT, key=idem_key, response=response)
        return jsonify(response), 201

    @bp.post("/drafts/<draft_id>/submit")
    def submit_draft_route(draft_id: str):
        require_human_action()
        from services.proposals.drafts import submit_draft

        try:
            result = submit_draft(draft_id, actor=actor_for_write("human"))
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
                actor=actor_for_write("human"),
            )
        except ValueError as exc:
            code = 409 if str(exc) == "IDEMPOTENCY_MISMATCH" else 400
            payload, code = public_error({"ok": False, "error": str(exc)}, code)
            return jsonify(payload), code
        return jsonify({"ok": True, **result}), 200

    return bp
