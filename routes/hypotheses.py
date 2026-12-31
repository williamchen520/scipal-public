"""S7 hypothesis API surface for the DSH panel.

Thin adapter over services.hypothesis. No automatic judgment; promote is the
only path that creates a claim and requires explicit human text.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request
from werkzeug.exceptions import HTTPException

from contracts.public_error import public_error
from services.hypothesis import candidates, registry
from services.security.human_action import require_human_action
from services.security.object_acl import ObjectRef, authorize_object, visible_rows
from services.security.principal import current
from services.hypothesis.evidence import hypothesis_evidence

HUMAN_GATED_ACTIONS = {"assess", "review", "reopen", "promote"}


def _body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("JSON object required")
    return data


def _error(exc: Exception):
    text = str(exc)
    code = 404 if "not found" in text.lower() else 400
    payload, status = public_error({"ok": False, "error": text}, code)
    return jsonify(payload), status


def build_hypotheses_blueprint() -> Blueprint:
    bp = Blueprint("hypotheses", __name__, url_prefix="/api/hypotheses")

    def _actor() -> str:
        principal = current()
        return principal.user_id if principal is not None else "local"

    def _visible(row: dict) -> bool:
        principal = current()
        if principal is None:
            return True
        return authorize_object(
            principal,
            "read",
            ObjectRef(
                "hypothesis",
                str(row.get("hypothesis_id") or ""),
                str(row.get("workspace_id") or ""),
                str(row.get("owner_id") or ""),
                "workspace",
            ),
        ).allowed

    @bp.before_request
    def _hypothesis_owner():
        hypothesis_id = (request.view_args or {}).get("hypothesis_id")
        if not hypothesis_id or current() is None:
            return None
        row = registry.get_hypothesis(str(hypothesis_id))
        if not row or not _visible(row):
            return jsonify({"ok": False, "error": "hypothesis not found"}), 404
        return None

    @bp.post("")
    def create_hypothesis():
        try:
            data = _body()
            row = registry.create_hypothesis(
                str(data.get("title") or ""),
                str(data.get("statement") or ""),
                owner_id=_actor(),
                rationale=str(data.get("rationale") or ""),
                workspace_id=current().workspace_id if current() is not None else "ws_default",
            )
            return jsonify({"ok": True, "hypothesis": row}), 201
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @bp.get("")
    def list_hypotheses():
        limit = request.args.get("limit", 50, type=int)
        principal = current()
        rows = registry.list_hypotheses(limit, workspace_id=principal.workspace_id if principal is not None else "")
        rows = visible_rows(
            principal,
            rows,
            resource_type="hypothesis",
            default_visibility="workspace",
        )
        return jsonify({"ok": True, "hypotheses": rows})

    @bp.get("/<hypothesis_id>")
    def get_hypothesis(hypothesis_id: str):
        row = registry.get_hypothesis(hypothesis_id)
        if not row:
            return jsonify({"ok": False, "error": "hypothesis not found"}), 404
        return jsonify({"ok": True, "hypothesis": row})

    @bp.post("/<hypothesis_id>/actions")
    def action(hypothesis_id: str):
        try:
            data = _body()
            name = str(data.get("action") or "")
            if name in HUMAN_GATED_ACTIONS:
                require_human_action()
            if name == "add_version":
                result = registry.add_version(
                    hypothesis_id,
                    str(data.get("statement") or ""),
                    rationale=str(data.get("rationale") or ""),
                    actor=_actor(),
                )
            elif name == "add_mechanism":
                result = candidates.add_mechanism(
                    hypothesis_id,
                    str(data.get("label") or ""),
                    str(data.get("description") or ""),
                )
            elif name == "collect":
                result = candidates.collect(
                    hypothesis_id,
                    str(data.get("query") or ""),
                    limit=int(data.get("limit") or 10),
                    mechanism_id=str(data.get("mechanism_id") or ""),
                    actor=_actor(),
                )
            elif name == "assess":
                result = registry.assess(
                    hypothesis_id,
                    str(data.get("status") or ""),
                    rationale=str(data.get("rationale") or ""),
                    assessor_id=_actor(),
                )
            elif name == "review":
                result = candidates.review(
                    str(data.get("candidate_id") or ""),
                    str(data.get("status") or ""),
                    actor=_actor(),
                    rationale=str(data.get("rationale") or ""),
                )
            elif name == "reopen":
                result = candidates.reopen(
                    str(data.get("candidate_id") or ""),
                    actor=_actor(),
                )
            elif name == "promote":
                result = candidates.promote_candidate(
                    str(data.get("candidate_id") or ""),
                    str(data.get("claim_text") or ""),
                    title=str(data.get("title") or ""),
                    relation=str(data.get("relation") or "neutral"),
                    actor=_actor(),
                    rationale=str(data.get("rationale") or ""),
                )
            else:
                raise ValueError("unsupported action")
            return jsonify({"ok": True, "result": result})
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @bp.get("/<hypothesis_id>/candidates")
    def list_candidates(hypothesis_id: str):
        return jsonify(
            {
                "ok": True,
                "candidates": candidates.list_candidates(
                    hypothesis_id, request.args.get("status", "")
                ),
            }
        )

    @bp.get("/<hypothesis_id>/coverage")
    def coverage(hypothesis_id: str):
        return jsonify({"ok": True, "coverage": candidates.coverage(hypothesis_id)})

    @bp.get("/<hypothesis_id>/evidence")
    def evidence(hypothesis_id: str):
        try:
            return jsonify({"ok": True, "evidence": hypothesis_evidence(hypothesis_id)})
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    return bp
