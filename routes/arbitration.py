"""H5 arbitration workbench API over claim_card_events."""
from __future__ import annotations

from collections import Counter

from flask import Blueprint, jsonify, request

from services.claims import pg_read
from services.review import tickets
from services.security.human_action import require_human_action


def build_arbitration_blueprint() -> Blueprint:
    bp = Blueprint("arbitration", __name__, url_prefix="/api/arbitration")

    @bp.get("/tickets")
    def list_tickets():
        return jsonify({"tickets": tickets.list_tickets(limit=200)})

    @bp.get("/tickets/<claim_id>")
    def get_ticket(claim_id: str):
        claim = pg_read.get_claim(claim_id)
        if not claim:
            return jsonify({"error": "claim not found"}), 404
        ticket = tickets.get_ticket(claim_id)
        evidence = list(claim.get("evidence") or [])
        counts = Counter(str(item.get("relation") or "") for item in evidence)
        return jsonify(
            {
                "claim_id": claim_id,
                "claim_text": claim.get("claim_text"),
                "status": claim.get("status"),
                "scope": claim.get("scope"),
                "ticket": ticket,
                "evidence": {
                    "supports": counts.get("supports", 0),
                    "opposes": counts.get("opposes", 0),
                    "neutral": counts.get("neutral", 0),
                    "total": len(evidence),
                },
            }
        )

    @bp.post("/tickets/<claim_id>/action")
    def action(claim_id: str):
        require_human_action()
        data = request.get_json(silent=True) or {}
        name = str(data.get("action") or "").strip()
        reason = str(data.get("reason") or "").strip()
        actor = str(data.get("actor") or "human").strip()
        try:
            result = tickets.transition(claim_id, name, actor=actor, reason=reason, apply=True)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify(result)

    return bp
