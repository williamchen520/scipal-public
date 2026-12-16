"""Independent arbitration contracts.

This package must not import claims, review, or evidence providers. It may
import only the shared EvidenceRef type.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, Sequence

from services.evidence.ref import EvidenceRef

CASE_STATES = {
    "none",
    "pending",
    "reviewing",
    "accepted_main",
    "accepted_side",
    "rejected_rerun",
    "disputed",
}
STANCES = {"supports", "opposes", "neutral"}
ACTIONS = {"open", "reviewing", "accept_main", "accept_side", "reject_rerun", "disputed"}
FEEDBACK_CAUSES = {
    "evidence_missing",
    "independence_violation",
    "stale_evidence",
    "policy_mismatch",
    "other",
}


class ArbitrationError(ValueError):
    """Invalid arbitration contract or transition."""


@dataclass(frozen=True)
class ArbitrationSubject:
    subject_type: str  # claim | run | artifact
    subject_id: str
    workspace_id: str = ""

    def __post_init__(self) -> None:
        if not self.subject_type or not self.subject_id:
            raise ArbitrationError("subject_type and subject_id are required")


@dataclass(frozen=True)
class EvidencePosition:
    position_id: str
    agent_id: str
    stance: str
    evidence_refs: tuple[EvidenceRef, ...] = ()
    agent_version: str = ""
    rationale: str = ""
    confidence: float | None = None

    def __post_init__(self) -> None:
        if self.stance not in STANCES:
            raise ArbitrationError(f"invalid stance: {self.stance}")
        if not self.agent_id:
            raise ArbitrationError("agent_id is required")


@dataclass(frozen=True)
class ArbitrationPolicy:
    policy_id: str = "default"
    conflict_rule: str = "supports_and_opposes"
    independence_rule: str = "distinct_agents"
    quorum: int = 1
    human_required: bool = True

    def __post_init__(self) -> None:
        if self.conflict_rule not in {"supports_and_opposes", "none"}:
            raise ArbitrationError(f"invalid conflict_rule: {self.conflict_rule}")
        if self.independence_rule not in {"distinct_agents", "distinct_sources", "none"}:
            raise ArbitrationError(f"invalid independence_rule: {self.independence_rule}")
        if self.quorum < 1:
            raise ArbitrationError("quorum must be >= 1")


@dataclass(frozen=True)
class ArbitrationCase:
    case_id: str
    subject: ArbitrationSubject
    policy: ArbitrationPolicy
    positions: tuple[EvidencePosition, ...] = ()
    opened_by: str = ""
    opened_at: str = ""


@dataclass(frozen=True)
class ArbitrationDecision:
    case_id: str
    state: str
    outcome: str = "none"
    reason: str = ""
    winning_position_id: str | None = None
    human_required: bool = True
    policy_id: str = "default"
    conflict: bool = False
    independent_agents: int = 0
    feedback: tuple[ArbitrationFeedback, ...] = ()


@dataclass(frozen=True)
class ArbitrationFeedback:
    feedback_id: str
    case_id: str
    target_agent_id: str
    target_step: str
    parameter: str
    current_value: Any = None
    suggested_value: Any = None
    bounds: tuple[Any, Any] | None = None
    reason: str = ""
    evidence_refs: tuple[EvidenceRef, ...] = ()
    confidence: float | None = None
    requires_human: bool = True
    status: str = "pending"
    cause: str = ""

    def __post_init__(self) -> None:
        if not self.feedback_id or not self.case_id:
            raise ArbitrationError("feedback_id and case_id are required")
        if not self.target_agent_id or not self.parameter:
            raise ArbitrationError("target_agent_id and parameter are required")
        if self.bounds is not None and len(self.bounds) != 2:
            raise ArbitrationError("bounds must contain two values")
        if self.status not in {"pending", "applied", "rejected", "superseded"}:
            raise ArbitrationError(f"invalid feedback status: {self.status!r}")
        if self.cause and self.cause not in FEEDBACK_CAUSES:
            raise ArbitrationError(f"invalid feedback cause: {self.cause!r}")


@dataclass(frozen=True)
class Assessment:
    """An arbiter's advisory assessment; never a direct decision."""

    agent_id: str
    case_id: str
    recommendation: str
    reason: str = ""
    confidence: float | None = None


class ArbitrationPort(Protocol):
    def open(self, case: ArbitrationCase) -> ArbitrationCase: ...
    def evaluate(self, case: ArbitrationCase) -> ArbitrationDecision: ...
    def transition(self, case_id: str, action: str, *, actor: str, reason: str = "") -> ArbitrationDecision: ...
    def get(self, case_id: str) -> ArbitrationCase | None: ...
    def list(self, subject_type: str = "", subject_id: str = "") -> list[ArbitrationCase]: ...


class EvidenceProvider(Protocol):
    def collect(self, subject: ArbitrationSubject) -> Sequence[EvidencePosition]: ...


class ArbiterPlugin(Protocol):
    def assess(self, case: ArbitrationCase) -> Assessment: ...
