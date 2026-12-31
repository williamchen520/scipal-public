"""H5.6 Harness adapter over H5.5 materialized bundle validation."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from code_rag.sandbox_validation import (
    SandboxValidationError,
    validate_bundle_in_sandbox,
)
from services.harness.adapters.base import AdapterError, ExecutionResult
from services.harness.contracts import Snapshot, TraceEvent, TrialSpec
from services.harness.materialization import MATERIALIZATION_ACTUAL_SCHEMA

MaterializationLoader = Callable[[TrialSpec, Snapshot | None], dict[str, Any]]
SandboxValidator = Callable[..., dict[str, Any]]

_MATERIALIZATION_ERROR_CODES = {
    "bundle_required",
    "bundle_schema_mismatch",
    "bundle_kind_mismatch",
    "bundle_hash_mismatch",
    "bundle_id_mismatch",
    "bundle_files_required",
    "invalid_bundle_file",
    "invalid_bundle_path",
    "duplicate_bundle_file",
    "workspace_not_found",
    "workspace_unreadable",
    "workspace_symlink",
    "workspace_special_file",
    "workspace_file_missing",
    "workspace_extra_file",
    "workspace_file_unreadable",
    "workspace_file_hash_mismatch",
    "artifact_dir_inside_workspace",
    "artifact_dir_not_directory",
    "artifact_dir_not_empty",
    "invalid_timeout",
    "nothing_requested",
}


def _failure_stage(code: str) -> str:
    if not code:
        return ""
    if code in _MATERIALIZATION_ERROR_CODES or code.startswith(
        ("bundle_", "workspace_", "invalid_bundle")
    ):
        return "materialization"
    return "execution"


def _load_fixture(trial: TrialSpec, _snapshot: Snapshot | None) -> dict[str, Any]:
    reference = str(trial.fixture_ref or "").strip()
    if not reference:
        raise AdapterError("materialization fixture_ref is required")
    path = Path(reference).expanduser()
    if not path.is_file():
        raise AdapterError(f"materialization fixture not found: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AdapterError(f"materialization fixture is invalid: {exc}") from exc
    if not isinstance(value, dict):
        raise AdapterError("materialization fixture must be a JSON object")
    return value


def _output_text(validation: dict[str, Any]) -> str:
    parts: list[str] = []
    for phase in ("entrypoint", "tests"):
        step = validation.get(phase)
        if not isinstance(step, dict):
            continue
        for key in ("stdout", "stderr"):
            text = str(step.get(key) or "")
            if text:
                parts.append(text)
    return "\n".join(parts)


def _failed_validation(bundle: dict[str, Any], code: str, message: str) -> dict[str, Any]:
    return {
        "schema": "scipal.sandbox_validation.v1",
        "kind": "sandbox_validation",
        "status": "failed",
        "failure_code": code,
        "failures": [code],
        "bundle_id": str(bundle.get("bundle_id") or ""),
        "bundle_hash": str(bundle.get("bundle_hash") or ""),
        "dependencies": {
            "status": "not_run",
            "failure_code": "",
            "checked": [],
            "installed": {},
            "missing": [],
            "optional_skipped": [],
        },
        "entrypoint": {
            "status": "not_run",
            "failure_code": "",
            "executed": False,
            "command": [],
        },
        "tests": {
            "status": "not_run",
            "failure_code": "",
            "executed": False,
            "command": [],
            "targets": [],
        },
        "artifacts": [],
        "provenance": {
            "bundle_hash": str(bundle.get("bundle_hash") or ""),
            "workspace_files_verified": False,
        },
        "error": message[:1000],
    }


def _materialization_actual(
    bundle: dict[str, Any],
    validation: dict[str, Any],
) -> dict[str, Any]:
    failure_code = str(validation.get("failure_code") or "")
    stage = _failure_stage(failure_code)
    artifacts = validation.get("artifacts")
    if not isinstance(artifacts, list):
        artifacts = []
    artifact_paths = sorted(
        str(item.get("path") or "")
        for item in artifacts
        if isinstance(item, dict)
    )
    actual = {
        "schema": MATERIALIZATION_ACTUAL_SCHEMA,
        "status": str(validation.get("status") or "failed"),
        "failure_stage": stage,
        "failure_code": failure_code,
        "bundle": bundle,
        "bundle_id": str(
            validation.get("bundle_id") or bundle.get("bundle_id") or ""
        ),
        "bundle_hash": str(
            validation.get("bundle_hash") or bundle.get("bundle_hash") or ""
        ),
        "validation": validation,
        "dependencies": validation.get("dependencies") or {},
        "entrypoint": validation.get("entrypoint") or {},
        "tests": validation.get("tests") or {},
        "artifacts": artifacts,
        "artifact_paths": artifact_paths,
        "output_text": _output_text(validation),
    }
    return actual


class MaterializationAdapter:
    """Load an H5.4 result and validate it through H5.5."""

    def __init__(
        self,
        *,
        loader: MaterializationLoader | None = None,
        validator: SandboxValidator | None = None,
    ) -> None:
        self.loader = loader or _load_fixture
        self.validator = validator or validate_bundle_in_sandbox

    def execute(
        self,
        trial: TrialSpec,
        snapshot: Snapshot | None = None,
    ) -> ExecutionResult:
        context = self.loader(trial, snapshot)
        if not isinstance(context, dict):
            raise AdapterError("materialization context must be an object")
        bundle = context.get("bundle")
        workspace = context.get("workspace_path")
        if not isinstance(bundle, dict) or not str(workspace or "").strip():
            raise AdapterError(
                "materialization context requires bundle object and workspace_path"
            )
        timeout = context.get("timeout", 120)
        try:
            validation = self.validator(
                bundle,
                str(workspace),
                image=str(context.get("image") or ""),
                timeout=int(timeout),
                run_entrypoint=bool(context.get("run_entrypoint", True)),
                run_tests=bool(context.get("run_tests", True)),
                check_optional_dependencies=bool(
                    context.get("check_optional_dependencies", False)
                ),
            )
        except SandboxValidationError as exc:
            validation = _failed_validation(bundle, exc.code, str(exc))
        if not isinstance(validation, dict):
            raise AdapterError("sandbox validator must return an object")
        actual = _materialization_actual(bundle, validation)
        trace = (
            TraceEvent(
                1,
                "materialization",
                {
                    "bundle_id": actual["bundle_id"],
                    "bundle_hash": actual["bundle_hash"],
                    "file_count": len(bundle.get("files") or []),
                    "status": actual["status"],
                    "failure_stage": actual["failure_stage"],
                },
            ),
            TraceEvent(
                2,
                "sandbox",
                {
                    "status": actual["status"],
                    "failure_code": actual["failure_code"],
                    "failure_stage": actual["failure_stage"],
                    "artifact_count": len(actual["artifacts"]),
                },
            ),
        )
        metrics = {
            "bundle_id": actual["bundle_id"],
            "bundle_hash": actual["bundle_hash"],
            "file_count": len(bundle.get("files") or []),
            "status": actual["status"],
            "failure_stage": actual["failure_stage"],
        }
        return ExecutionResult(actual, trace=trace, metrics=metrics)
