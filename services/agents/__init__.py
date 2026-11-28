"""Agent plugin contracts (C1a)."""
from __future__ import annotations

from services.agents.contracts import (
    AgentContractError,
    AgentManifest,
    AgentResult,
    ArbitrationPolicy,
    ArtifactRef,
    ParameterSpec,
    Permissions,
    SubjectRef,
)
from services.agents.feedback import FeedbackError, FeedbackHandler, FeedbackOutcome, FeedbackRouter
from services.agents.intake import ArbitrationIntake, IntakeOutcome
from services.agents.registry import AgentAdapter, AgentRegistry

__all__ = [
    "AgentContractError",
    "AgentManifest",
    "AgentResult",
    "ArbitrationPolicy",
    "ArtifactRef",
    "ParameterSpec",
    "Permissions",
    "SubjectRef",
    "ArbitrationIntake",
    "AgentAdapter",
    "AgentRegistry",
    "FeedbackError",
    "FeedbackHandler",
    "FeedbackOutcome",
    "FeedbackRouter",
    "IntakeOutcome",
]
