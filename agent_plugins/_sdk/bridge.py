"""Runtime bridge for bio plugins.

The bridge is the only path from SciPal into a bio plugin and back. It:

1. validates the input envelope before dispatch;
2. rejects hypotheses that are outside the bio scope;
3. validates the output artifact or failure envelope;
4. converts native exceptions into `BioFailure` so they cannot pierce the
   main request path.

It deliberately has no imports from `services.*`; the bridge is the boundary.
"""
from __future__ import annotations

from typing import Any

from .contracts import (
    SCOPE_TYPES,
    BioArtifact,
    BioContractError,
    BioFailure,
    BioInput,
    BioPluginPort,
)


class BioBridge:
    def __init__(self, plugin: BioPluginPort, scope_types: set[str] | None = None) -> None:
        self.plugin = plugin
        self.scope_types = set(scope_types or SCOPE_TYPES)

    def validate_input(self, data: dict[str, Any] | BioInput) -> BioInput:
        if isinstance(data, BioInput):
            return data
        if not isinstance(data, dict):
            raise BioContractError("bio input must be an object")
        return BioInput.from_dict(data)

    def validate_output(self, data: dict[str, Any] | BioArtifact) -> BioArtifact:
        if isinstance(data, BioArtifact):
            data = data.to_dict()
        if not isinstance(data, dict):
            raise BioContractError("bio output must be an Artifact object")
        return BioArtifact.from_dict(data)

    def validate_failure(self, data: dict[str, Any] | BioFailure) -> BioFailure:
        if isinstance(data, BioFailure):
            return data
        if not isinstance(data, dict):
            raise BioContractError("bio failure must be an object")
        partial = tuple(self.validate_output(item) for item in data.get("partial_artifacts") or ())
        return BioFailure(
            code=str(data.get("code") or ""),
            message=str(data.get("message") or ""),
            retryable=bool(data.get("retryable", False)),
            partial_artifacts=partial,
            audit_trace_ref=str(data.get("audit_trace_ref") or ""),
        )

    def _receipt(self, code: str, message: str, audit_trace_ref: str = "", retryable: bool = False) -> BioFailure:
        return BioFailure(
            code=code,
            message=message,
            retryable=retryable,
            audit_trace_ref=audit_trace_ref,
        )

    def dispatch(self, data: dict[str, Any] | BioInput) -> BioArtifact | BioFailure:
        try:
            request = self.validate_input(data)
        except BioContractError as exc:
            return self._receipt("invalid_input", str(exc))

        if request.analysis_type not in self.scope_types:
            return self._receipt(
                "scope_rejected",
                f"bio scope rejected: {request.analysis_type or 'missing analysis_type'}",
                str(request.parameters.get("audit_trace_ref") or ""),
            )

        try:
            result = self.plugin.run(request)
        except Exception as exc:  # native errors must not pierce the main flow
            return self._receipt(
                "tool_error",
                f"{type(exc).__name__}: {exc}",
                str(request.parameters.get("audit_trace_ref") or ""),
                retryable=True,
            )

        try:
            if isinstance(result, BioFailure) or isinstance(result, dict) and "code" in result:
                return self.validate_failure(result)
            return self.validate_output(result)
        except BioContractError as exc:
            return self._receipt(
                "tool_error",
                f"bio output contract violation: {exc}",
                str(request.parameters.get("audit_trace_ref") or ""),
            )
