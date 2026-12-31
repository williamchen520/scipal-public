"""H4: Harness adapter over BioRunnerPort (Nextflow/TES execution boundary)."""
from __future__ import annotations

import unittest

from services.harness.adapters import AdapterError, BioRunnerAdapter
from services.harness.contracts import TrialSpec
from services.runtime.bio_runner import (
    RunRequest,
    RunResult,
    RunnerReceipt,
    RunnerStatus,
)


class FakeRunner:
    def __init__(self, result_status="completed"):
        self.result_status = result_status
        self.request = None
        self.cancelled = []

    def submit(self, request):
        self.request = request
        return RunnerReceipt("job_1", status="running")

    def status(self, runner_job_id):
        return RunnerStatus(runner_job_id, "completed")

    def collect(self, runner_job_id):
        return RunResult(
            runner_job_id,
            self.result_status,
            actual={"mapping_rate": 0.91},
            metrics={"cost_usd": 0.02},
            error_code="" if self.result_status == "completed" else "tool_error",
        )

    def cancel(self, runner_job_id):
        self.cancelled.append(runner_job_id)
        return RunnerReceipt(runner_job_id, status="cancelled")


def _request(_trial, _snapshot):
    return RunRequest(
        run_id="hrun_1",
        workspace_id="ws_1",
        experiment_id="exp_1",
        tool_id="scanpy.qc",
        tool_version="1.0.0",
        engine_ref="nextflow:scanpy/qc@1.0.0",
        image_digest="sha256:" + "a" * 64,
        parameter_set_id="params_1",
        parameter_version="v1",
        idempotency_key="harness-job-1",
    )


class BioRunnerAdapterTest(unittest.TestCase):
    def test_completed_runner_maps_actual_metrics_and_trace(self):
        runner = FakeRunner("completed")
        result = BioRunnerAdapter(runner, _request, poll_interval=0).execute(
            TrialSpec("t1", "bio"),
        )
        self.assertEqual(result.actual["mapping_rate"], 0.91)
        self.assertEqual(result.metrics["cost_usd"], 0.02)
        self.assertEqual(result.metrics["runner_status"], "completed")
        self.assertEqual(result.trace[0].kind, "runner")
        self.assertEqual(runner.request.idempotency_key, "harness-job-1")

    def test_failed_runner_raises_adapter_error(self):
        runner = FakeRunner("failed")
        with self.assertRaises(AdapterError) as ctx:
            BioRunnerAdapter(runner, _request, poll_interval=0).execute(
                TrialSpec("t1", "bio"),
            )
        self.assertIn("runner job job_1 ended failed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
