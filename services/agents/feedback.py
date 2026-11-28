"""Feedback routing (C3): arbitration feedback -> agent handler."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from services.agents.contracts import AgentManifest, AgentResult
from services.arbitration.contracts import ArbitrationFeedback


class FeedbackError(ValueError):
    """Invalid feedback or handler."""


@dataclass(frozen=True)
class FeedbackOutcome:
    applied: bool
    result: AgentResult | None = None
    reason: str = ""


class FeedbackHandler(Protocol):
    def apply(self, feedback: ArbitrationFeedback) -> AgentResult: ...


class FeedbackRouter:
    def __init__(self) -> None:
        self._handlers: dict[str, FeedbackHandler] = {}

    def register(self, agent_id: str, handler: FeedbackHandler) -> None:
        if not agent_id:
            raise FeedbackError("agent_id is required")
        if agent_id in self._handlers:
            raise FeedbackError(f"duplicate feedback handler: {agent_id}")
        self._handlers[agent_id] = handler

    def route(
        self,
        feedback: ArbitrationFeedback,
        manifest: AgentManifest,
        *,
        human_approved: bool = False,
    ) -> FeedbackOutcome:
        if feedback.target_agent_id != manifest.agent_id:
            return FeedbackOutcome(False, reason="agent mismatch")
        if feedback.requires_human and not human_approved:
            return FeedbackOutcome(False, reason="human approval required")
        spec = next((item for item in manifest.adjustable_parameters if item.name == feedback.parameter), None)
        if spec is None:
            return FeedbackOutcome(False, reason=f"parameter not adjustable: {feedback.parameter}")
        if not _allowed(spec, feedback.suggested_value):
            return FeedbackOutcome(False, reason=f"suggested value out of bounds: {feedback.suggested_value!r}")
        handler = self._handlers.get(feedback.target_agent_id)
        if handler is None:
            return FeedbackOutcome(False, reason="no feedback handler")
        result = handler.apply(feedback)
        return FeedbackOutcome(True, result=result, reason="applied")


def _allowed(spec, value) -> bool:
    if value is None:
        return False
    if spec.type in {"number", "integer"}:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return False
        if spec.min is not None and number < spec.min:
            return False
        if spec.max is not None and number > spec.max:
            return False
        return True
    if spec.type == "enum":
        return value in spec.values
    if spec.type == "boolean":
        return isinstance(value, bool)
    return isinstance(value, str)
