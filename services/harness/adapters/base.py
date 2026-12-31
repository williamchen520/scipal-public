"""Execution adapter contracts for Harness H3."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from services.harness.contracts import Snapshot, TraceEvent, TrialSpec


class AdapterError(RuntimeError):
    """Harness execution adapter failed."""


@dataclass(frozen=True)
class ExecutionResult:
    actual: Any
    trace: tuple[TraceEvent, ...] = ()
    metrics: dict[str, Any] = field(default_factory=dict)


class ExecutionAdapter(Protocol):
    def execute(self, trial: TrialSpec, snapshot: Snapshot | None) -> ExecutionResult: ...
