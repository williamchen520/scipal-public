"""Execution-time data/workspace policy (P1-4)."""
from __future__ import annotations

from typing import Any

from services.runtime.bio_runner import RunRequest

DATA_CLASS_ORDER = {"raw": 0, "mixed": 1, "public": 2}


class ExecutionPolicyError(ValueError):
    pass


def _tool_class(tool: dict[str, Any]) -> str:
    profile = tool.get("resource_profile") or {}
    return str(profile.get("data_class") or "raw").strip().lower()


def validate_run_request(request: RunRequest, tool: dict[str, Any] | None) -> None:
    if tool is None:
        raise ExecutionPolicyError("tool is not registered for this workspace")
    if str(tool.get("workspace_id") or "") != request.workspace_id:
        raise ExecutionPolicyError("tool belongs to a different workspace")
    if str(tool.get("status") or "") != "active":
        raise ExecutionPolicyError("tool is not active")
    if str(tool.get("image_digest") or "") != request.image_digest:
        raise ExecutionPolicyError("tool image_digest does not match the run request")
    if str(tool.get("engine_ref") or "") != request.engine_ref:
        raise ExecutionPolicyError("tool engine_ref does not match the run request")
    if str(tool.get("version") or "") != request.tool_version:
        raise ExecutionPolicyError("tool version does not match the run request")
    if str(tool.get("container_image") or "") != request.container_image:
        raise ExecutionPolicyError("tool container_image does not match the run request")
    if request.engine_ref.startswith("nextflow:") and not request.container_image:
        raise ExecutionPolicyError("Nextflow runs require a pinned container_image")

    tool_class = _tool_class(tool)
    if tool_class not in DATA_CLASS_ORDER:
        raise ExecutionPolicyError(f"invalid tool data_class: {tool_class!r}")
    if DATA_CLASS_ORDER[request.data_class] < DATA_CLASS_ORDER[tool_class]:
        raise ExecutionPolicyError(
            f"tool data_class {tool_class!r} cannot handle {request.data_class!r} input"
        )
    profile = tool.get("resource_profile") or {}
    if request.data_class in {"raw", "mixed"} and (profile.get("network") or profile.get("cloud")):
        raise ExecutionPolicyError("raw/mixed data cannot use network or cloud permissions")
