"""Deterministic in-memory arbitration engine for Phase A.

No database, no agent imports. Phase B will add the persisted store behind the
same ArbitrationPort.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from services.arbitration.contracts import (
    ACTIONS,
    ArbitrationCase,
    ArbitrationDecision,
    ArbitrationError,
    ArbitrationSubject,
)

TRANSITIONS = {
    "none": {"pending"},
    "pending": {"reviewing", "disputed"},
    "reviewing": {"accepted_main", "accepted_side", "rejected_rerun", "disputed"},
    "disputed": {"reviewing", "rejected_rerun"},
    "accepted_main": {"disputed"},
    "accepted_side": {"disputed"},
    "rejected_rerun": {"reviewing"},
}
ACTION_TARGET = {
    "open": "pending",
    "reviewing": "reviewing",
    "accept_main": "accepted_main",
    "accept_side": "accepted_side",
    "reject_rerun": "rejected_rerun",
    "disputed": "disputed",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class InMemoryArbitrationEngine:
    """Phase A engine: contracts and state transitions, no persistence."""

    def __init__(self) -> None:
        self._cases: dict[str, ArbitrationCase] = {}
        self._states: dict[str, str] = {}
        self._decisions: dict[str, ArbitrationDecision] = {}

    def open(self, case: ArbitrationCase) -> ArbitrationCase:
        case_id = case.case_id or f"case_{uuid.uuid4().hex[:16]}"
        opened_at = case.opened_at or _now()
        stored = ArbitrationCase(
            case_id=case_id,
            subject=case.subject,
            policy=case.policy,
            positions=case.positions,
            opened_by=case.opened_by,
            opened_at=opened_at,
        )
        if case_id in self._cases:
            raise ArbitrationError(f"case already exists: {case_id}")
        self._cases[case_id] = stored
        self._states[case_id] = "pending"
        self._decisions[case_id] = self.evaluate(stored)
        return stored

    def evaluate(self, case: ArbitrationCase) -> ArbitrationDecision:
        supports = [p for p in case.positions if p.stance == "supports"]
        opposes = [p for p in case.positions if p.stance == "opposes"]
        agents = {p.agent_id for p in case.positions if p.agent_id}
        conflict = case.policy.conflict_rule == "supports_and_opposes" and bool(supports) and bool(opposes)
        state = "pending" if conflict else "none"
        reason = "supports and opposes present" if conflict else "no conflict under policy"
        return ArbitrationDecision(
            case_id=case.case_id,
            state=state,
            outcome="none",
            reason=reason,
            winning_position_id=None,
            human_required=case.policy.human_required or conflict,
            policy_id=case.policy.policy_id,
            conflict=conflict,
            independent_agents=len(agents),
        )

    def transition(self, case_id: str, action: str, *, actor: str, reason: str = "") -> ArbitrationDecision:
        if action not in ACTIONS:
            raise ArbitrationError(f"unknown arbitration action: {action}")
        current = self._states.get(case_id)
        if current is None:
            raise ArbitrationError(f"case not found: {case_id}")
        target = ACTION_TARGET[action]
        if target not in TRANSITIONS.get(current, set()):
            raise ArbitrationError(f"invalid transition: {current} -> {target}")
        self._states[case_id] = target
        case = self._cases[case_id]
        decision = ArbitrationDecision(
            case_id=case_id,
            state=target,
            outcome=target,
            reason=reason,
            winning_position_id=None,
            human_required=case.policy.human_required,
            policy_id=case.policy.policy_id,
            conflict=target in {"pending", "reviewing", "disputed"},
            independent_agents=len({p.agent_id for p in case.positions if p.agent_id}),
        )
        self._decisions[case_id] = decision
        return decision

    def get(self, case_id: str) -> ArbitrationCase | None:
        return self._cases.get(case_id)

    def list(self, subject_type: str = "", subject_id: str = "") -> list[ArbitrationCase]:
        cases = list(self._cases.values())
        if subject_type:
            cases = [c for c in cases if c.subject.subject_type == subject_type]
        if subject_id:
            cases = [c for c in cases if c.subject.subject_id == subject_id]
        return sorted(cases, key=lambda c: c.opened_at, reverse=True)

    def decision(self, case_id: str) -> ArbitrationDecision | None:
        return self._decisions.get(case_id)
