"""S4.1: execute one Scanpy HPC step through the signed site runner path.

The runner is a BioRunnerPort adapter around ScanpyHpcStepRunner. Step references
are carried in RunRequest.parameters so a signed bundle can be claimed by the
outbound SiteRunnerClient without a second job model.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from services.runtime.bio_runner import (
    ArtifactRef,
    RunContractError,
    RunRequest,
    RunResult,
    RunnerReceipt,
    RunnerStatus,
)
from services.runtime.scanpy_hpc_runner import ScanpyHpcStepRunner


class ScanpyStepSiteRunner:
    def __init__(self, step_runner: ScanpyHpcStepRunner, *, allowed_input_roots: tuple[str | Path, ...] = ()) -> None:
        self.step_runner = step_runner
        self.allowed_input_roots = tuple(Path(item).expanduser().resolve() for item in allowed_input_roots)
        self._results: dict[str, dict[str, Any]] = {}
        self._status: dict[str, str] = {}

    def _job_id(self, request: RunRequest) -> str:
        raw = f"{request.workspace_id}:{request.idempotency_key}:{request.parameters.get('step_id', '')}".encode()
        return "step_" + hashlib.sha256(raw).hexdigest()[:16]

    def _validate_input(self, value: str) -> Path:
        path = Path(value).expanduser().resolve()
        if self.allowed_input_roots and not any(path == root or path.is_relative_to(root) for root in self.allowed_input_roots):
            raise RunContractError("step input is outside allowed input roots")
        return path

    def submit(self, request: RunRequest) -> RunnerReceipt:
        params = request.parameters or {}
        step_id = str(params.get("step_id") or "").strip()
        input_path = str(params.get("input_path") or "").strip()
        if not step_id or not input_path:
            raise RunContractError("step_id and input_path are required in parameters")
        input_file = self._validate_input(input_path)
        job_id = self._job_id(request)
        if job_id in self._results:
            return RunnerReceipt(runner_job_id=job_id, status=self._status[job_id])
        result = self.step_runner.execute_step(
            step_id, input_file, params.get("step_params") if isinstance(params.get("step_params"), dict) else {},
            str(params.get("data_path") or ""), node_id=str(params.get("node_id") or step_id),
        )
        self._results[job_id] = result
        self._status[job_id] = "completed"
        return RunnerReceipt(runner_job_id=job_id, status="completed")

    def status(self, runner_job_id: str) -> RunnerStatus:
        if runner_job_id not in self._status:
            raise RunContractError(f"runner job not found: {runner_job_id}")
        return RunnerStatus(runner_job_id=runner_job_id, status=self._status[runner_job_id])

    def collect(self, runner_job_id: str) -> RunResult:
        result = self._results.get(runner_job_id)
        if result is None:
            raise RunContractError(f"runner job not found: {runner_job_id}")
        refs = tuple(
            ArtifactRef(
                artifact_id=str(item.get("artifact_id") or ""),
                sha256=str(item.get("sha256") or ""),
                media_type=str(item.get("media_type") or ""),
                role=str(item.get("role") or "output"),
            )
            for item in result.get("artifact_refs") or []
            if isinstance(item, dict)
        )
        return RunResult(
            runner_job_id=runner_job_id, status="completed",
            actual={"step_id": result.get("step_id"), "output_path": result.get("output_path")},
            metrics=result.get("metrics") or {}, artifact_refs=refs,
        )

    def cancel(self, runner_job_id: str) -> RunnerReceipt:
        return RunnerReceipt(runner_job_id=runner_job_id, accepted=False, status=self._status.get(runner_job_id, "cancelled"))
