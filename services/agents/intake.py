"""ArbitrationIntake (C1b): normalize AgentResult into an ArbitrationCase.

This module may import arbitration contracts; arbitration must not import it.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from services.agents.contracts import AgentManifest, AgentResult
from services.arbitration.contracts import ArbitrationDecision, ArbitrationSubject, EvidencePosition
from services.arbitration.service import ArbitrationService

try:
    import jsonschema
except ImportError:  # pragma: no cover - environment fallback
    jsonschema = None


@dataclass(frozen=True)
class IntakeOutcome:
    accepted: bool
    case_id: str = ""
    decision: ArbitrationDecision | None = None
    reason: str = ""


def _position_id(result: AgentResult, index: int) -> str:
    raw = f"{result.result_id}:{index}"
    return "pos_agent_" + hashlib.sha1(raw.encode()).hexdigest()[:20]


class ArbitrationIntake:
    def __init__(self, service: ArbitrationService | None = None) -> None:
        self.service = service or ArbitrationService()

    def submit(self, result: AgentResult, manifest: AgentManifest, *, force: bool = False) -> IntakeOutcome:
        if result.agent_id != manifest.agent_id or result.agent_version != manifest.version:
            return IntakeOutcome(False, reason="agent id/version mismatch")
        if result.status != "completed":
            return IntakeOutcome(False, reason=f"status is {result.status}")
        if not result.evidence_refs:
            return IntakeOutcome(False, reason="no evidence_refs")
        if jsonschema is not None:
            try:
                jsonschema.validate(result.actual, manifest.output_schema)
            except Exception as exc:  # noqa: BLE001
                return IntakeOutcome(False, reason=f"output_schema: {exc}")
        policy = manifest.arbitration_policy
        if policy.intake == "manual" and not force:
            return IntakeOutcome(False, reason="manual intake required")
        subject = ArbitrationSubject(
            subject_type=result.subject_ref.subject_type,
            subject_id=result.subject_ref.subject_id,
            workspace_id=result.subject_ref.workspace_id,
        )
        positions = tuple(
            EvidencePosition(
                position_id=_position_id(result, index),
                agent_id=result.agent_id,
                agent_version=result.agent_version,
                stance=policy.default_stance,
                evidence_refs=(ref,),
                rationale=f"agent result {result.result_id}",
            )
            for index, ref in enumerate(result.evidence_refs)
        )
        decision = self.service.evaluate_subject(subject, positions)
        if policy.intake == "on_conflict" and not force and not decision.conflict:
            return IntakeOutcome(False, reason="no conflict under on_conflict policy")
        case = self.service.ensure_case(
            subject,
            positions,
            actor="agent",
            reason=f"agent result {result.result_id}",
        )
        final = self.service.evaluate_subject(subject, positions)
        return IntakeOutcome(True, case_id=case.case_id, decision=final, reason="accepted")
