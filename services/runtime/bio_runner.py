"""Bio run contract and execution-plane Port (P0-1/P0-2).

SciPal owns run metadata; a Runner owns compute. This module deliberately
contains no Flask route, database write, or process launch.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from services.agents.contracts import ArtifactRef

RUN_STATUSES = {
    "queued", "running", "paused", "waiting_human", "completed", "failed", "cancelled",
}
RUN_PHASES = {"parameter", "execution", "result"}
DATA_CLASSES = {"raw", "public", "mixed"}
RESULT_STATUSES = {"completed", "failed", "cancelled"}
ERROR_CODES = {
    "invalid_input", "scope_rejected", "runner_unavailable", "timeout",
    "oom", "tool_error", "qc_failed", "cancelled", "unknown",
}
TRANSITIONS = {
    "queued": {"running", "cancelled"},
    "running": {"paused", "waiting_human", "completed", "failed", "cancelled"},
    "paused": {"running", "cancelled"},
    "waiting_human": {"running", "failed", "cancelled"},
}


class RunContractError(ValueError):
    """Invalid run request, receipt, status, result, or transition."""


def _required(value: Any, name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise RunContractError(f"{name} is required")
    return text


@dataclass(frozen=True)
class RunRequest:
    run_id: str
    workspace_id: str
    experiment_id: str
    tool_id: str
    tool_version: str
    engine_ref: str
    image_digest: str
    parameter_set_id: str
    parameter_version: str
    parameters: dict[str, Any] = field(default_factory=dict)
    input_artifact_refs: tuple[ArtifactRef, ...] = ()
    data_class: str = "raw"
    idempotency_key: str = ""
    correlation_id: str = ""

    def __post_init__(self) -> None:
        for name in (
            "run_id", "workspace_id", "experiment_id", "tool_id", "tool_version",
            "engine_ref", "image_digest", "parameter_set_id", "parameter_version",
            "idempotency_key",
        ):
            _required(getattr(self, name), name)
        if self.data_class not in DATA_CLASSES:
            raise RunContractError(f"invalid data_class: {self.data_class!r}")
        if not isinstance(self.parameters, dict):
            raise RunContractError("parameters must be an object")
        if not all(isinstance(item, ArtifactRef) for item in self.input_artifact_refs):
            raise RunContractError("input_artifact_refs must contain ArtifactRef")

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "workspace_id": self.workspace_id,
            "experiment_id": self.experiment_id,
            "tool_id": self.tool_id,
            "tool_version": self.tool_version,
            "engine_ref": self.engine_ref,
            "image_digest": self.image_digest,
            "parameter_set_id": self.parameter_set_id,
            "parameter_version": self.parameter_version,
            "parameters": self.parameters,
            "input_artifact_refs": [item.__dict__ for item in self.input_artifact_refs],
            "data_class": self.data_class,
            "idempotency_key": self.idempotency_key,
            "correlation_id": self.correlation_id,
        }


@dataclass(frozen=True)
class RunnerReceipt:
    runner_job_id: str
    accepted: bool = True
    status: str = "queued"
    external_uri: str = ""

    def __post_init__(self) -> None:
        _required(self.runner_job_id, "runner_job_id")
        if self.status not in RUN_STATUSES:
            raise RunContractError(f"invalid runner status: {self.status!r}")


@dataclass(frozen=True)
class RunnerStatus:
    runner_job_id: str
    status: str
    phase: str = "execution"
    progress: float | str | None = None
    message: str = ""
    updated_at: str = ""

    def __post_init__(self) -> None:
        _required(self.runner_job_id, "runner_job_id")
        if self.status not in RUN_STATUSES:
            raise RunContractError(f"invalid runner status: {self.status!r}")
        if self.phase not in RUN_PHASES:
            raise RunContractError(f"invalid run phase: {self.phase!r}")


@dataclass(frozen=True)
class RunResult:
    runner_job_id: str
    status: str
    actual: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    artifact_refs: tuple[ArtifactRef, ...] = ()
    log_refs: tuple[str, ...] = ()
    error_code: str = ""
    error_message: str = ""
    started_at: str = ""
    finished_at: str = ""

    def __post_init__(self) -> None:
        _required(self.runner_job_id, "runner_job_id")
        if self.status not in RESULT_STATUSES:
            raise RunContractError(f"invalid result status: {self.status!r}")
        if not isinstance(self.actual, dict) or not isinstance(self.metrics, dict):
            raise RunContractError("actual and metrics must be objects")
        if not all(isinstance(item, ArtifactRef) for item in self.artifact_refs):
            raise RunContractError("artifact_refs must contain ArtifactRef")
        if self.error_code and self.error_code not in ERROR_CODES:
            raise RunContractError(f"invalid error_code: {self.error_code!r}")
        if self.status in {"failed", "cancelled"}:
            if any(item.role in {"output", "result"} for item in self.artifact_refs):
                raise RunContractError("failed/cancelled run cannot produce a successful artifact")
            if not self.error_code:
                raise RunContractError("failed/cancelled run requires error_code")


class BioRunnerPort(Protocol):
    """Execution-plane contract. No SciPal code is imported by a Runner."""

    def submit(self, request: RunRequest) -> RunnerReceipt: ...
    def status(self, runner_job_id: str) -> RunnerStatus: ...
    def collect(self, runner_job_id: str) -> RunResult: ...
    def cancel(self, runner_job_id: str) -> RunnerReceipt: ...


def assert_transition(current: str, target: str) -> None:
    if current not in RUN_STATUSES or target not in RUN_STATUSES:
        raise RunContractError(f"invalid transition: {current!r} -> {target!r}")
    if target not in TRANSITIONS.get(current, set()):
        raise RunContractError(f"invalid transition: {current!r} -> {target!r}")
