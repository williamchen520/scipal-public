"""E11 adaptation from execution-api/v1 requests to the authenticated Bio run path."""

from __future__ import annotations

from typing import Any

from services.runtime.execution_api_contract import ExecutionApiError, validate_request


def adapt_execution_request(payload: dict[str, Any], *, workspace_id: str) -> dict[str, Any]:
    """Validate an external request and translate it to a create_bio_run payload."""
    request = validate_request(payload)
    for field in ("priority", "output_contract"):
        if request.get(field) not in (None, "", {}):
            raise ExecutionApiError(
                f"{field} is reserved and not supported by execution-api/v1",
                "unsupported_execution_field",
            )
    if str(request.get("workspace_id") or "") != str(workspace_id or ""):
        raise ExecutionApiError("request workspace does not match session workspace", "workspace_mismatch")
    tool = request.get("tool") if isinstance(request.get("tool"), dict) else {}
    tool_id = str(tool.get("tool_id") or tool.get("id") or request.get("tool_id") or "").strip()
    tool_version = str(
        tool.get("tool_version") or tool.get("version") or request.get("tool_version") or "",
    ).strip()
    if not tool_id or not tool_version:
        raise ExecutionApiError("execution request requires tool_id and tool_version", "tool_required")
    refs: list[dict[str, Any]] = []
    for index, item in enumerate(request.get("inputs") or []):
        artifact_id = str(item.get("artifact_id") or item.get("uri") or "").strip()
        if not artifact_id:
            raise ExecutionApiError(f"input[{index}] requires artifact_id or uri", "invalid_input")
        checksum = str(item.get("checksum") or "")
        if not checksum.startswith("sha256:"):
            raise ExecutionApiError(f"input[{index}] checksum must be sha256", "invalid_input")
        refs.append({
            "artifact_id": artifact_id,
            "sha256": checksum[len("sha256:"):],
            "media_type": str(item.get("media_type") or ""),
            "role": "input",
        })
    adapted: dict[str, Any] = {
        "tool_id": tool_id,
        "tool_version": tool_version,
        "parameters": dict(request.get("parameters") or {}),
        "idempotency_key": str(request.get("idempotency_key") or ""),
        "input_artifact_refs": refs,
        "data_class": str(request.get("data_class") or "raw"),
    }
    for key in (
        "site_id", "experiment_id", "case_id", "task_graph_id", "plan_hash",
        "code_derivation_id", "tool_release_id", "correlation_id",
        "execution_mode", "validation_tier", "sampling_manifest_id", "validation_id",
        "base_step_id", "base_checkpoint_id",
    ):
        value = request.get(key)
        if value is not None and str(value) != "":
            adapted[key] = value
    if not adapted.get("correlation_id"):
        adapted["correlation_id"] = str(request.get("run_id") or "")
    return {
        "api_version": str(request.get("api_version") or ""),
        "external_run_id": str(request.get("run_id") or ""),
        "trace_id": str(request.get("trace_id") or ""),
        "bio_run_payload": adapted,
    }
