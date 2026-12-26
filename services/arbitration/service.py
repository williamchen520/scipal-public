"""Claims-facing arbitration service (Phase C).

The service is the only writer of arbitration.cases/events for claims. It
maps claim evidence into the provider-agnostic contracts.
"""
from __future__ import annotations

import hashlib
from typing import Any

from services.arbitration.contracts import (
    ArbitrationCase,
    ArbitrationDecision,
    ArbitrationPolicy,
    ArbitrationSubject,
    EvidencePosition,
)
from services.arbitration.engine import ACTION_TARGET, TRANSITIONS, InMemoryArbitrationEngine
from services.arbitration.store import PostgresArbitrationStore
from services.evidence.ref import EvidenceRef

AGENT_BY_KIND = {
    "literature": "literature_rag",
    "code": "code_rag",
    "computed": "bio_runner",
}


def _position_id(claim_id: str, item: dict[str, Any], index: int) -> str:
    raw = f"{claim_id}:{item.get('evidence_id') or index}"
    return "pos_claim_" + hashlib.sha1(raw.encode()).hexdigest()[:20]


def _case_id(claim_id: str) -> str:
    return "case_claim_" + hashlib.sha1(claim_id.encode()).hexdigest()[:16]


def _subject_case_id(subject: ArbitrationSubject) -> str:
    raw = f"{subject.subject_type}:{subject.subject_id}"
    return f"case_{subject.subject_type}_" + hashlib.sha1(raw.encode()).hexdigest()[:16]


def positions_for_claim(claim: dict[str, Any]) -> tuple[EvidencePosition, ...]:
    claim_id = str(claim.get("claim_id") or "")
    positions = []
    for index, item in enumerate(claim.get("evidence") or []):
        ref = EvidenceRef.from_claim_row(item)
        kind = ref.source_kind if ref.source_kind in AGENT_BY_KIND else "literature"
        relation = str(item.get("relation") or "neutral")
        if relation not in {"supports", "opposes", "neutral"}:
            relation = "neutral"
        positions.append(
            EvidencePosition(
                position_id=_position_id(claim_id, item, index),
                agent_id=AGENT_BY_KIND[kind],
                stance=relation,
                evidence_refs=(ref,),
                rationale="mapped from claim evidence",
            )
        )
    return tuple(positions)


class ArbitrationService:
    def __init__(self, store: PostgresArbitrationStore | None = None) -> None:
        self.store = store or PostgresArbitrationStore()
        self.engine = InMemoryArbitrationEngine()

    def latest_for(self, subject_type: str, subject_id: str) -> ArbitrationCase | None:
        cases = self.store.list_cases(subject_type=subject_type, subject_id=subject_id)
        return cases[0] if cases else None

    def latest_case(self, claim_id: str) -> ArbitrationCase | None:
        return self.latest_for("claim", claim_id)

    def state_for(self, subject_type: str, subject_id: str) -> str:
        case = self.latest_for(subject_type, subject_id)
        if not case:
            return "none"
        return self.store.state(case.case_id) or "none"

    def state(self, claim_id: str) -> str:
        return self.state_for("claim", claim_id)

    def evaluate_subject(
        self,
        subject: ArbitrationSubject,
        positions: tuple[EvidencePosition, ...] | None = None,
    ) -> ArbitrationDecision:
        positions = positions if positions is not None else ()
        case = self.latest_for(subject.subject_type, subject.subject_id)
        if case is None:
            case = ArbitrationCase(
                case_id=_subject_case_id(subject),
                subject=subject,
                policy=ArbitrationPolicy(),
                positions=positions,
            )
        decision = self.engine.evaluate(case)
        state = self.store.state(case.case_id) if self.store.get_case(case.case_id) else None
        if state:
            decision = ArbitrationDecision(
                case_id=decision.case_id,
                state=state,
                outcome=state,
                reason=decision.reason,
                winning_position_id=decision.winning_position_id,
                human_required=case.policy.human_required,
                policy_id=case.policy.policy_id,
                conflict=decision.conflict,
                independent_agents=decision.independent_agents,
            )
        return decision

    def evaluate_claim(self, claim_id: str, positions: tuple[EvidencePosition, ...] | None = None) -> ArbitrationDecision:
        return self.evaluate_subject(
            ArbitrationSubject(subject_type="claim", subject_id=claim_id),
            positions,
        )

    def ensure_case(
        self,
        subject: ArbitrationSubject,
        positions: tuple[EvidencePosition, ...],
        *,
        policy: ArbitrationPolicy | None = None,
        actor: str = "system",
        reason: str = "conflicting agent evidence",
    ) -> ArbitrationCase:
        from services.security.enforcement import require_service_authorization

        require_service_authorization("write")
        existing = self.latest_for(subject.subject_type, subject.subject_id)
        if existing:
            return existing
        with self.store.transaction() as pg:
            case = self.store.create_case(
                ArbitrationCase(
                    case_id=_subject_case_id(subject),
                    subject=subject,
                    policy=policy or ArbitrationPolicy(),
                    positions=positions,
                    opened_by=actor,
                ),
                conn=pg,
            )
            for position in positions:
                self.store.add_position(case.case_id, position, conn=pg)
            self.store.append_event(
                case.case_id,
                "ticket:open",
                actor=actor,
                payload={"reason": reason},
                conn=pg,
            )
            self.store.update_state(case.case_id, "pending", conn=pg)
            pg.commit()
        return case

    def ensure_claim_case(
        self,
        claim_id: str,
        positions: tuple[EvidencePosition, ...],
        *,
        actor: str = "system",
        reason: str = "conflicting claim evidence",
    ) -> ArbitrationCase:
        return self.ensure_case(
            ArbitrationSubject(subject_type="claim", subject_id=claim_id),
            positions,
            actor=actor,
            reason=reason,
        )

    def get_case(self, case_id: str) -> ArbitrationCase | None:
        return self.store.get_case(case_id)

    def transition_case(self, case_id: str, action: str, *, actor: str, reason: str = "") -> ArbitrationDecision:
        from services.security.enforcement import require_service_authorization

        require_service_authorization("write")
        case = self.store.get_case(case_id)
        if case is None:
            raise ValueError("arbitration case not found")
        with self.store.transaction() as pg:
            current = self.store.state(case_id, conn=pg) or "none"
            target = ACTION_TARGET.get(action)
            if not target:
                raise ValueError(f"unknown arbitration action: {action}")
            if target not in TRANSITIONS.get(current, set()):
                raise ValueError(f"invalid transition: {current} -> {target}")
            self.store.update_state(case_id, target, conn=pg)
            self.store.append_event(
                case_id,
                f"ticket:{action}",
                actor=actor,
                payload={"reason": reason},
                conn=pg,
            )
            pg.commit()
        return ArbitrationDecision(
            case_id=case_id,
            state=target,
            outcome=target,
            reason=reason,
            human_required=True,
            policy_id=case.policy.policy_id,
            conflict=target in {"pending", "reviewing", "disputed"},
        )

    def transition_claim(self, claim_id: str, action: str, *, actor: str, reason: str = "") -> ArbitrationDecision:
        case = self.latest_case(claim_id)
        if case is None:
            raise ValueError("arbitration case not found")
        return self.transition_case(case.case_id, action, actor=actor, reason=reason)

    def list_cases(self, subject_type: str = "", subject_id: str = "") -> list[ArbitrationCase]:
        return self.store.list_cases(subject_type=subject_type, subject_id=subject_id)

    def find_precedents(
        self, subject_type: str, subject_id: str, *, query: str = "", limit: int = 5,
        actor: str = "system", workspace_id: str = "",
    ) -> list[dict[str, Any]]:
        """Read-only advisory precedents; never evidence positions or state changes."""
        from services.arbitration.precedents import find_precedents

        workspace_id = str(workspace_id or "").strip()
        if not workspace_id:
            raise ValueError("workspace_id is required for precedent lookup")
        cases = self.store.list_cases(
            subject_type=subject_type,
            workspace_id=workspace_id,
        )
        states = {case.case_id: self.store.state(case.case_id) or "none" for case in cases}
        results = find_precedents(
            cases,
            subject_type=subject_type,
            subject_id=subject_id,
            query=query,
            limit=limit,
            states=states,
            workspace_id=workspace_id,
        )
        if hasattr(self.store, "append_precedent_audit"):
            self.store.append_precedent_audit(
                workspace_id=workspace_id,
                subject_type=subject_type,
                subject_id=subject_id,
                query=query,
                case_ids=[item["case_id"] for item in results],
                actor=actor,
            )
        return results
