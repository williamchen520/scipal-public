"""Harness contracts (H1). No MCP, no execution adapter."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

RUN_STATUSES = {"queued", "running", "completed", "failed", "cancelled"}


class HarnessError(ValueError):
    """Invalid harness contract or state."""


@dataclass(frozen=True)
class TrialSpec:
    trial_id: str
    name: str
    fixture_ref: str = ""
    agent_ref: str = ""
    assertions: tuple[dict[str, Any], ...] = ()
    tool_policy: dict[str, Any] = field(default_factory=dict)
    snapshot_policy: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.trial_id or not self.name:
            raise HarnessError("trial_id and name are required")


@dataclass(frozen=True)
class Snapshot:
    snapshot_id: str
    dataset_hash: str = ""
    tool_versions: dict[str, Any] = field(default_factory=dict)
    model_ref: str = ""
    prompt_hash: str = ""
    image_digest: str = ""
    seed: str = ""


@dataclass(frozen=True)
class AssertionResult:
    name: str
    kind: str
    passed: bool
    expected: Any = None
    actual: Any = None
    reason: str = ""


@dataclass(frozen=True)
class TraceEvent:
    seq: int
    kind: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TrialRun:
    run_id: str
    trial_id: str
    status: str
    snapshot_id: str = ""
    idempotency_key: str = ""
    result: dict[str, Any] = field(default_factory=dict)
    error: str = ""
    assertions: tuple[AssertionResult, ...] = ()
