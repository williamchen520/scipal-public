"""Harness adapter over the existing BioRunnerPort execution boundary.

This is intentionally runner-agnostic: NextflowBioRunner and the HPC/TES
runner can be plugged in by supplying a RunRequest builder. The adapter only
waits for the runner and maps its RunResult into a Harness ExecutionResult.
"""
from __future__ import annotations

import time
from typing import Callable

from services.harness.adapters.base import AdapterError, ExecutionResult
from services.harness.contracts import Snapshot, TraceEvent, TrialSpec
from services.runtime.bio_runner import BioRunnerPort, RunRequest

RequestBuilder = Callable[[TrialSpec, Snapshot | None], RunRequest]


class BioRunnerAdapter:
    def __init__(
        self,
        runner: BioRunnerPort,
        request_builder: RequestBuilder,
        *,
        poll_interval: float = 0.1,
        timeout_seconds: float = 0.0,
    ) -> None:
        self.runner = runner
        self.request_builder = request_builder
        self.poll_interval = max(0.0, float(poll_interval))
        self.timeout_seconds = max(0.0, float(timeout_seconds))

    def execute(self, trial: TrialSpec, snapshot: Snapshot | None = None) -> ExecutionResult:
        request = self.request_builder(trial, snapshot)
        receipt = self.runner.submit(request)
        deadline = (
            time.monotonic() + self.timeout_seconds
            if self.timeout_seconds > 0
            else None
        )
        while True:
            status = self.runner.status(receipt.runner_job_id)
            if status.status in {"completed", "failed", "cancelled"}:
                result = self.runner.collect(receipt.runner_job_id)
                if result.status != "completed":
                    detail = " ".join(
                        item for item in (result.error_code, result.error_message) if item
                    )
                    raise AdapterError(
                        f"runner job {receipt.runner_job_id} ended {result.status}: {detail}".strip()
                    )
                trace = (
                    TraceEvent(
                        1,
                        "runner",
                        {
                            "runner_job_id": result.runner_job_id,
                            "status": result.status,
                        },
                    ),
                )
                metrics = {
                    **result.metrics,
                    "runner_job_id": result.runner_job_id,
                    "runner_status": result.status,
                }
                return ExecutionResult(result.actual, trace=trace, metrics=metrics)
            if deadline is not None and time.monotonic() >= deadline:
                self.runner.cancel(receipt.runner_job_id)
                raise AdapterError(f"runner job timed out: {receipt.runner_job_id}")
            if self.poll_interval:
                time.sleep(self.poll_interval)
