"""K4: contract-bound adapter selection for CLI / Python / Nextflow."""

from __future__ import annotations

from typing import Any

from services.runtime.tool_contracts import contract_body, contract_hash


class AdapterError(ValueError):
    def __init__(self, message: str, code: str = "adapter_error") -> None:
        super().__init__(message)
        self.code = code


def adapter_kind(tool: dict[str, Any]) -> str:
    engine_ref = str(tool.get("engine_ref") or "")
    entrypoint = str(tool.get("entrypoint") or "")
    if engine_ref.startswith("nextflow:"):
        return "nextflow"
    if engine_ref.startswith("python:") or entrypoint.endswith(".py"):
        return "python"
    return "cli"


def build_adapter_plan(tool: dict[str, Any], contract: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(tool, dict) or not isinstance(contract, dict):
        raise AdapterError("tool and contract must be objects", "invalid_request")
    if contract.get("status") != "approved":
        raise AdapterError("tool contract is not approved", "contract_not_approved")
    body = contract_body(contract)
    digest = str(contract.get("contract_hash") or "")
    if not digest or contract_hash(body) != digest:
        raise AdapterError("tool contract hash mismatch", "contract_hash_mismatch")
    bound_id = str(contract.get("contract_id") or "")
    bound_hash = str(tool.get("contract_hash") or "")
    if bound_hash and bound_hash != digest:
        raise AdapterError("tool contract_hash mismatch", "contract_hash_mismatch")
    kind = adapter_kind(tool)
    entrypoint = str(tool.get("entrypoint") or "")
    engine_ref = str(tool.get("engine_ref") or "")
    container_image = str(tool.get("container_image") or "")
    if kind == "nextflow":
        if not engine_ref.startswith("nextflow:"):
            raise AdapterError("nextflow adapter requires nextflow engine_ref", "invalid_engine_ref")
        if not container_image:
            raise AdapterError("nextflow adapter requires container_image", "container_image_required")
    elif kind == "python":
        if not entrypoint:
            raise AdapterError("python adapter requires entrypoint", "entrypoint_required")
    else:
        if not entrypoint:
            raise AdapterError("cli adapter requires entrypoint", "entrypoint_required")
    return {
        "adapter": kind,
        "contract_id": bound_id,
        "contract_hash": digest,
        "tool_id": tool.get("tool_id"),
        "tool_version": tool.get("version"),
        "entrypoint": entrypoint,
        "engine_ref": engine_ref,
        "image_digest": tool.get("image_digest"),
        "container_image": container_image,
        "params_schema": body.get("params_schema") or {},
        "critical_parameters": list(body.get("critical_parameters") or []),
        "gate_policy": body.get("gate_policy") or {},
    }


def build_adapter_runner(plan: dict[str, Any], *, job_root: str, nextflow_bin: str = "nextflow",
                         spawn: Any = None) -> Any:
    """Build the local runner for a validated adapter plan."""
    adapter = str(plan.get("adapter") or "")
    if adapter == "nextflow":
        from services.runtime.nextflow_runner import NextflowBioRunner, NextflowConfig
        return NextflowBioRunner(NextflowConfig(job_root=job_root, nextflow_bin=nextflow_bin,
                                                spawn=spawn or __import__("subprocess").Popen))
    if adapter in {"python", "cli"}:
        from services.runtime.entrypoint_runner import EntrypointBioRunner, EntrypointConfig
        return EntrypointBioRunner(EntrypointConfig(
            entrypoint=str(plan.get("entrypoint") or ""), adapter=adapter, job_root=job_root,
        ))
    raise AdapterError(f"unsupported adapter: {adapter}", "unsupported_adapter")
