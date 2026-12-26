"""E15 Decision Trace format for explainable agent/plugin executions."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

from utils.prompt_guard import redact_secrets

TRACE_VERSION = "decision-trace/v1"
DECISION_TYPES = (
    "tool_selection", "backend_selection", "parameter", "approval",
    "retry", "policy", "artifact", "result",
)


class DecisionTraceError(ValueError):
    def __init__(self, message: str, code: str = "invalid_decision_trace") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class DecisionStep:
    step_id: str
    decision_type: str
    selected: str
    alternatives: tuple[str, ...] = ()
    reason: str = ""
    source: str = ""
    evidence_refs: tuple[str, ...] = ()
    parameters: dict[str, Any] = field(default_factory=dict)
    attributes: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.step_id or not self.selected:
            raise DecisionTraceError("step_id and selected are required")
        if self.decision_type not in DECISION_TYPES:
            raise DecisionTraceError(f"invalid decision_type: {self.decision_type!r}")

    def as_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "decision_type": self.decision_type,
            "selected": self.selected,
            "alternatives": list(self.alternatives),
            "reason": self.reason,
            "source": self.source,
            "evidence_refs": list(self.evidence_refs),
            "parameters": dict(self.parameters),
            "attributes": dict(self.attributes),
        }


@dataclass(frozen=True)
class DecisionTrace:
    trace_version: str
    trace_id: str
    task_id: str
    run_id: str
    workspace_id: str
    stage: str
    created_at: str
    steps: tuple[DecisionStep, ...] = ()
    digest: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "trace_version": self.trace_version,
            "trace_id": self.trace_id,
            "task_id": self.task_id,
            "run_id": self.run_id,
            "workspace_id": self.workspace_id,
            "stage": self.stage,
            "created_at": self.created_at,
            "steps": [step.as_dict() for step in self.steps],
            "digest": self.digest,
        }


def _digest(payload: dict[str, Any]) -> str:
    body = {key: value for key, value in payload.items() if key != "digest"}
    return "sha256:" + hashlib.sha256(
        json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"),
    ).hexdigest()


class DecisionTraceBuilder:
    def __init__(
        self,
        *,
        trace_id: str,
        task_id: str = "",
        run_id: str = "",
        workspace_id: str = "",
        stage: str = "",
    ) -> None:
        self.trace_id = str(trace_id or "")
        if not self.trace_id:
            raise DecisionTraceError("trace_id is required")
        self.task_id = str(task_id or "")
        self.run_id = str(run_id or "")
        self.workspace_id = str(workspace_id or "")
        self.stage = str(stage or "")
        self._steps: list[DecisionStep] = []

    def add_decision(
        self,
        decision_type: str,
        selected: str,
        *,
        alternatives: Iterable[str] = (),
        reason: str = "",
        source: str = "",
        evidence_refs: Iterable[str] = (),
        parameters: Mapping[str, Any] | None = None,
        attributes: Mapping[str, Any] | None = None,
    ) -> DecisionStep:
        step = DecisionStep(
            step_id=f"step_{len(self._steps) + 1}",
            decision_type=decision_type,
            selected=str(selected),
            alternatives=tuple(str(item) for item in alternatives),
            reason=redact_secrets(str(reason or "")),
            source=str(source or ""),
            evidence_refs=tuple(str(item) for item in evidence_refs),
            parameters=dict(parameters or {}),
            attributes=dict(attributes or {}),
        )
        self._steps.append(step)
        return step

    def add_parameter(
        self,
        name: str,
        value: Any,
        *,
        source: str,
        evidence_refs: Iterable[str] = (),
        sensitive: bool = False,
    ) -> DecisionStep:
        shown = "[REDACTED]" if sensitive else redact_secrets(str(value)) if isinstance(value, str) else value
        return self.add_decision(
            "parameter", f"{name}={shown}", reason=f"parameter source: {source}",
            source=str(source or ""), evidence_refs=evidence_refs,
            parameters={str(name): shown},
        )

    def build(self) -> DecisionTrace:
        steps = tuple(self._steps)
        body = {
            "trace_version": TRACE_VERSION,
            "trace_id": self.trace_id,
            "task_id": self.task_id,
            "run_id": self.run_id,
            "workspace_id": self.workspace_id,
            "stage": self.stage,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "steps": [step.as_dict() for step in steps],
        }
        return DecisionTrace(
            trace_version=TRACE_VERSION,
            trace_id=self.trace_id,
            task_id=self.task_id,
            run_id=self.run_id,
            workspace_id=self.workspace_id,
            stage=self.stage,
            created_at=body["created_at"],
            steps=steps,
            digest=_digest(body),
        )


def validate_decision_trace(trace: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(trace, dict):
        return ["trace must be an object"]
    for field in ("trace_version", "trace_id", "created_at", "steps", "digest"):
        if field not in trace:
            errors.append(f"missing field: {field}")
    if trace.get("trace_version") != TRACE_VERSION:
        errors.append("unsupported trace_version")
    if not isinstance(trace.get("steps"), list):
        errors.append("steps must be a list")
        return errors
    for index, step in enumerate(trace["steps"]):
        if not isinstance(step, dict):
            errors.append(f"steps[{index}] must be an object")
            continue
        if step.get("decision_type") not in DECISION_TYPES:
            errors.append(f"steps[{index}].decision_type is invalid")
        for field in ("step_id", "selected"):
            if not step.get(field):
                errors.append(f"steps[{index}].{field} is required")
    if trace.get("digest") and trace.get("digest") != _digest(trace):
        errors.append("digest mismatch")
    return errors


def render_summary(trace: DecisionTrace | dict[str, Any]) -> str:
    value = trace.as_dict() if isinstance(trace, DecisionTrace) else dict(trace)
    lines = [
        f"Decision Trace {value.get('trace_id')} ({value.get('trace_version')})",
        f"task={value.get('task_id')} run={value.get('run_id')} stage={value.get('stage')}",
    ]
    for step in value.get("steps") or []:
        lines.append(
            f"- [{step.get('decision_type')}] {step.get('selected')} "
            f"(source={step.get('source')}; reason={step.get('reason')})"
        )
    return "\n".join(lines)
