"""Public SDK for bio Agent plugins.

Only this module (and `agent_plugins._sdk.bridge`) may be imported by
`agent_plugins.bio.*`; the plugin never sees core services.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

EVIDENCE_TYPE = "bio_analysis"
FAILURE_CODES = {
    "oom",
    "missing_reference",
    "partial",
    "tool_error",
    "invalid_input",
    "timeout",
    "scope_rejected",
}
SCOPE_TYPES = {
    "bulk_rnaseq",
    "single_cell",
    "spatial",
    "variant",
    "proteomics",
}
FORBIDDEN_STATE_KEYS = {
    "claim_state",
    "claim_status",
    "arbitration_state",
    "arbitration_status",
    "scope_status",
    "hitl_state",
}


class BioContractError(ValueError):
    """Invalid bio input, artifact or failure envelope."""


@dataclass(frozen=True)
class BioInput:
    hypothesis_id: str
    analysis_type: str = ""
    evidence_ids: tuple[str, ...] = ()
    dataset_refs: tuple[str, ...] = ()
    parameters: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.hypothesis_id:
            raise BioContractError("hypothesis_id is required")
        if not self.evidence_ids and not self.dataset_refs:
            raise BioContractError("evidence_ids or dataset_refs is required")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BioInput":
        return cls(
            hypothesis_id=str(data.get("hypothesis_id") or ""),
            analysis_type=str(data.get("analysis_type") or ""),
            evidence_ids=tuple(data.get("evidence_ids") or ()),
            dataset_refs=tuple(data.get("dataset_refs") or ()),
            parameters=dict(data.get("parameters") or {}),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "hypothesis_id": self.hypothesis_id,
            "analysis_type": self.analysis_type,
            "evidence_ids": list(self.evidence_ids),
            "dataset_refs": list(self.dataset_refs),
            "parameters": self.parameters,
        }


@dataclass(frozen=True)
class BioArtifact:
    artifact_id: str
    source_tool: str
    tool_version: str
    run_params: dict[str, Any]
    run_logs_ref: str
    content_ref: str
    audit_trace_ref: str
    evidence_type: str = EVIDENCE_TYPE

    def __post_init__(self) -> None:
        if not self.artifact_id:
            raise BioContractError("artifact_id is required")
        if self.evidence_type != EVIDENCE_TYPE:
            raise BioContractError(f"evidence_type must be {EVIDENCE_TYPE!r}")
        for name in ("source_tool", "tool_version", "run_logs_ref", "content_ref", "audit_trace_ref"):
            if not str(getattr(self, name)):
                raise BioContractError(f"{name} is required")
        if not isinstance(self.run_params, dict):
            raise BioContractError("run_params must be an object")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BioArtifact":
        unknown_state = FORBIDDEN_STATE_KEYS.intersection(data)
        if unknown_state:
            raise BioContractError(f"artifact cannot carry state: {sorted(unknown_state)}")
        return cls(
            artifact_id=str(data.get("artifact_id") or ""),
            evidence_type=str(data.get("evidence_type") or ""),
            source_tool=str(data.get("source_tool") or ""),
            tool_version=str(data.get("tool_version") or ""),
            run_params=dict(data.get("run_params") or {}),
            run_logs_ref=str(data.get("run_logs_ref") or ""),
            content_ref=str(data.get("content_ref") or ""),
            audit_trace_ref=str(data.get("audit_trace_ref") or ""),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact_id": self.artifact_id,
            "evidence_type": self.evidence_type,
            "source_tool": self.source_tool,
            "tool_version": self.tool_version,
            "run_params": self.run_params,
            "run_logs_ref": self.run_logs_ref,
            "content_ref": self.content_ref,
            "audit_trace_ref": self.audit_trace_ref,
        }


@dataclass(frozen=True)
class BioFailure:
    code: str
    message: str
    retryable: bool = False
    partial_artifacts: tuple[BioArtifact, ...] = ()
    audit_trace_ref: str = ""

    def __post_init__(self) -> None:
        if self.code not in FAILURE_CODES:
            raise BioContractError(f"invalid failure code: {self.code!r}")
        if not self.message:
            raise BioContractError("message is required")

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
            "partial_artifacts": [item.to_dict() for item in self.partial_artifacts],
            "audit_trace_ref": self.audit_trace_ref,
        }


class BioPluginPort(Protocol):
    """Every bio plugin implements exactly this entrypoint."""

    def run(self, request: BioInput) -> BioArtifact | BioFailure:
        ...
