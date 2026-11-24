"""S7 hypothesis API surface for the DSH panel.

Thin adapter over services.hypothesis. No automatic judgment; promote is the
only path that creates a claim and requires explicit human text.
"""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from services.hypothesis import candidates, registry
from services.hypothesis.evidence import hypothesis_evidence


def _body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("JSON object required")
    return data


def _error(exc: Exception):
    text = str(exc)
    code = 404 if "not found" in text.lower() else 400
    return jsonify({"ok": False, "error": text}), code


def build_hypotheses_blueprint() -> Blueprint:
    bp = Blueprint("hypotheses", __name__, url_prefix="/api/hypotheses")

    @bp.post("")
    def create_hypothesis():
        try:
            data = _body()
            row = registry.create_hypothesis(
                str(data.get("title") or ""),
                str(data.get("statement") or ""),
                owner_id=str(data.get("owner_id") or "local"),
                rationale=str(data.get("rationale") or ""),
                workspace_id=str(data.get("workspace_id") or "ws_default"),
            )
            return jsonify({"ok": True, "hypothesis": row}), 201
        except Exception as exc:  # noqa: BLE001
            return _error(exc)

    @bp.get("")
    def list_hypotheses():
        limit = request.args.get("limit", 50, type=int)
        return jsonify({"ok": True, "hypotheses": registry.list_hypotheses(limit)})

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
            if name == "add_version":
                result = registry.add_version(
                    hypothesis_id,
                    str(data.get("statement") or ""),
                    rationale=str(data.get("rationale") or ""),
                    actor=str(data.get("actor") or "local"),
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
                    actor=str(data.get("actor") or "local"),
                )
            elif name == "assess":
                result = registry.assess(
                    hypothesis_id,
                    str(data.get("status") or ""),
                    rationale=str(data.get("rationale") or ""),
                    assessor_id=str(data.get("assessor_id") or "local"),
                )
            elif name == "review":
                result = candidates.review(
                    str(data.get("candidate_id") or ""),
                    str(data.get("status") or ""),
                    actor=str(data.get("actor") or "local"),
                    rationale=str(data.get("rationale") or ""),
                )
            elif name == "reopen":
                result = candidates.reopen(
                    str(data.get("candidate_id") or ""),
                    actor=str(data.get("actor") or "local"),
                )
            elif name == "promote":
                result = candidates.promote_candidate(
                    str(data.get("candidate_id") or ""),
                    str(data.get("claim_text") or ""),
                    title=str(data.get("title") or ""),
                    relation=str(data.get("relation") or "neutral"),
                    actor=str(data.get("actor") or "local"),
                    rationale=str(data.get("rationale") or ""),
                )
            else:
                raise ValueError("unsupported action")
            return jsonify({"ok": True, "result": result})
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
