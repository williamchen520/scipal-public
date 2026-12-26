"""H5 arbitration workbench API over claim_card_events."""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from services.arbitration.contracts import ArbitrationFeedback
from services.arbitration.service import ArbitrationService, positions_for_claim
from services.claims import pg_read
from services.review import tickets
from services.security.human_action import require_human_action
from services.security.object_acl import ObjectRef, authorize_object
from services.evidence.ref import EvidenceRef
from services.security.principal import actor_for_write, current


def _case_json(case, state: str) -> dict:
    return {
        "case_id": case.case_id,
        "subject": {
            "subject_type": case.subject.subject_type,
            "subject_id": case.subject.subject_id,
            "workspace_id": case.subject.workspace_id,
        },
        "policy_id": case.policy.policy_id,
        "state": state,
        "positions": [
            {
                "position_id": position.position_id,
                "agent_id": position.agent_id,
                "agent_version": position.agent_version,
                "stance": position.stance,
                "rationale": position.rationale,
                "confidence": position.confidence,
                "evidence_refs": [ref.to_tree() for ref in position.evidence_refs],
            }
            for position in case.positions
        ],
    }


def _age_hours(ticket: dict) -> float | None:
    events = ticket.get("events") or []
    raw = str((events[0].get("created_at") if events else ticket.get("created_at")) or "").replace("Z", "+00:00")
    if not raw:
        return None
    try:
        created = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return round((datetime.now(timezone.utc) - created).total_seconds() / 3600, 1)


def build_arbitration_blueprint() -> Blueprint:
    bp = Blueprint("arbitration", __name__, url_prefix="/api/arbitration")

    def _visible(claim_id: str) -> bool:
        principal = current()
        if principal is None:
            return True
        claim = pg_read.get_claim(claim_id)
        if not claim:
            return False
        return authorize_object(
            principal,
            "read",
            ObjectRef(
                "claim",
                claim_id,
                str(claim.get("workspace_id") or ""),
                str(claim.get("owner_id") or ""),
                "workspace",
            ),
        ).allowed

    def _visible_case(case_id: str) -> bool:
        principal = current()
        case = ArbitrationService().get_case(case_id)
        if case is None:
            return False
        if principal is None:
            return True
        return authorize_object(
            principal,
            "read",
            ObjectRef(
                "arbitration_case",
                case_id,
                case.subject.workspace_id,
                "",
                "workspace",
            ),
        ).allowed

    @bp.before_request
    def _arbitration_owner():
        args = request.view_args or {}
        claim_id = args.get("claim_id")
        if claim_id and not _visible(str(claim_id)):
            return jsonify({"error": "claim not found"}), 404
        case_id = args.get("case_id")
        if case_id and not _visible_case(str(case_id)):
            return jsonify({"error": "case not found"}), 404
        return None

    @bp.get("/tickets")
    def list_tickets():
        legacy = tickets.list_tickets(limit=200)
        service = ArbitrationService()
        merged = {str(row["claim_id"]): {**row, "source": "legacy"} for row in legacy}
        cases = service.list_cases(subject_type="claim")
        states = service.store.states([case.case_id for case in cases])
        for case in cases:
            claim_id = case.subject.subject_id
            merged[claim_id] = {
                "claim_id": claim_id,
                "state": states.get(case.case_id, "none"),
                "created_at": case.opened_at,
                "updated_at": case.opened_at,
                "source": "arbitration",
            }
        rows = [row for row in merged.values() if _visible(str(row["claim_id"]))]
        for row in rows:
            row["age_hours"] = _age_hours(row)
            row["overdue"] = bool(
                row.get("state") in {"pending", "reviewing"}
                and row["age_hours"] is not None
                and row["age_hours"] >= 24
            )
        return jsonify({"tickets": rows})

    @bp.get("/tickets/<claim_id>")
    def get_ticket(claim_id: str):
        claim = pg_read.get_claim(claim_id)
        if not claim:
            return jsonify({"error": "claim not found"}), 404
        service = ArbitrationService()
        case = service.latest_case(claim_id)
        if case:
            ticket = {
                "claim_id": claim_id,
                "state": service.store.state(case.case_id) or "none",
                "events": service.store.events(case.case_id),
                "source": "arbitration",
            }
        else:
            ticket = {**tickets.get_ticket(claim_id), "source": "legacy"}
        evidence = list(claim.get("evidence") or [])
        counts = Counter(str(item.get("relation") or "") for item in evidence)
        items = [
            {
                "paper_id": item.get("paper_id"),
                "relation": item.get("relation"),
                "quote": item.get("quote"),
                "rationale": item.get("rationale"),
                "node_type": item.get("node_type"),
                "node_id": item.get("node_id"),
                "corpus_snapshot_id": item.get("corpus_snapshot_id"),
            }
            for item in evidence[:100]
        ]
        age_hours = _age_hours(ticket)
        overdue = bool(
            ticket.get("state") in {"pending", "reviewing"}
            and age_hours is not None
            and age_hours >= 24
        )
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
                    "items": items,
                },
                "age_hours": age_hours,
                "overdue": overdue,
            }
        )

    @bp.post("/tickets/<claim_id>/action")
    def action(claim_id: str):
        require_human_action()
        data = request.get_json(silent=True) or {}
        name = str(data.get("action") or "").strip()
        reason = str(data.get("reason") or "").strip()
        principal = current()
        actor = actor_for_write("human")
        try:
            service = ArbitrationService()
            if name == "open":
                claim = pg_read.get_claim(claim_id)
                if not claim:
                    return jsonify({"error": "claim not found"}), 404
                case = service.ensure_claim_case(
                    claim_id,
                    positions_for_claim(claim),
                    actor=actor,
                    reason=reason,
                )
                state = service.store.state(case.case_id) or "pending"
                return jsonify(
                    {
                        "ticket": {
                            "claim_id": claim_id,
                            "case_id": case.case_id,
                            "state": state,
                            "source": "arbitration",
                        },
                        "state": state,
                        "applied": True,
                    }
                )
            decision = service.transition_claim(claim_id, name, actor=actor, reason=reason)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({"ticket": {"claim_id": claim_id, "state": decision.state}, "state": decision.state, "applied": True})

    @bp.get("/cases")
    def cases():
        service = ArbitrationService()
        cases = service.list_cases(
            subject_type=str(request.args.get("subject_type") or ""),
            subject_id=str(request.args.get("subject_id") or ""),
        )
        states = service.store.states([case.case_id for case in cases])
        return jsonify({
            "cases": [_case_json(case, states.get(case.case_id, "none")) for case in cases],
        })

    @bp.get("/cases/<case_id>")
    def case(case_id: str):
        service = ArbitrationService()
        item = service.get_case(case_id)
        if item is None:
            return jsonify({"error": "case not found"}), 404
        state = service.store.state(case_id) or "none"
        return jsonify({"case": _case_json(item, state)})

    @bp.post("/cases/<case_id>/action")
    def case_action(case_id: str):
        require_human_action()
        data = request.get_json(silent=True) or {}
        name = str(data.get("action") or "").strip()
        reason = str(data.get("reason") or "").strip()
        principal = current()
        actor = actor_for_write("human")
        try:
            decision = ArbitrationService().transition_case(
                case_id, name, actor=actor, reason=reason,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({
            "case": {"case_id": case_id, "state": decision.state},
            "state": decision.state,
            "applied": True,
        })

    @bp.get("/cases/<case_id>/feedback")
    def feedback_list(case_id: str):
        service = ArbitrationService()
        if service.get_case(case_id) is None:
            return jsonify({"error": "case not found"}), 404
        return jsonify({
            "feedbacks": service.store.list_feedbacks(
                case_id, str(request.args.get("status") or "")
            ),
        })

    @bp.post("/cases/<case_id>/feedback")
    def feedback_create(case_id: str):
        service = ArbitrationService()
        if service.get_case(case_id) is None:
            return jsonify({"error": "case not found"}), 404
        data = request.get_json(silent=True) or {}
        try:
            bounds = tuple(data["bounds"]) if data.get("bounds") is not None else None
            feedback = ArbitrationFeedback(
                feedback_id=str(data.get("feedback_id") or ("fb_" + uuid.uuid4().hex[:16])),
                case_id=case_id,
                target_agent_id=str(data.get("target_agent_id") or ""),
                target_step=str(data.get("target_step") or ""),
                parameter=str(data.get("parameter") or ""),
                current_value=data.get("current_value"),
                suggested_value=data.get("suggested_value"),
                bounds=bounds,
                reason=str(data.get("reason") or ""),
                evidence_refs=tuple(
                    EvidenceRef.from_tree(item)
                    for item in (data.get("evidence_refs") or ())
                ),
                confidence=data.get("confidence"),
                requires_human=bool(data.get("requires_human", True)),
            )
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        service.store.add_feedback(feedback)
        return jsonify({"feedback": service.store.get_feedback(feedback.feedback_id)}), 201

    return bp
