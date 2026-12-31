"""Local deterministic handler adapter (H3).

Handlers are injected by the runner; no shell, no network, no arbitrary CLI.
"""
from __future__ import annotations

from typing import Any, Callable

from services.harness.adapters.base import AdapterError, ExecutionResult
from services.harness.contracts import Snapshot, TraceEvent, TrialSpec

Handler = Callable[[TrialSpec, Snapshot | None], Any]


class LocalAdapter:
    def __init__(self, handlers: dict[str, Handler] | None = None) -> None:
        self.handlers = handlers or {}

    def register(self, agent_ref: str, handler: Handler) -> None:
        self.handlers[agent_ref] = handler

    def execute(self, trial: TrialSpec, snapshot: Snapshot | None = None) -> ExecutionResult:
        handler = self.handlers.get(trial.agent_ref)
        if handler is None:
            raise AdapterError(f"no local handler for agent_ref: {trial.agent_ref!r}")
        value = handler(trial, snapshot)
        if isinstance(value, ExecutionResult):
            return value
        if isinstance(value, dict) and "actual" in value:
            return ExecutionResult(
                value["actual"],
                tuple(value.get("trace") or ()),
                dict(value.get("metrics") or {}),
            )
        return ExecutionResult(value)
