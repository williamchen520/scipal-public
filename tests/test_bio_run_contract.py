"""P0-1/P0-2: bio run contract and migration."""

from __future__ import annotations

import unittest
from pathlib import Path

from services.agents.contracts import ArtifactRef
from services.runtime.bio_runner import (
    FixtureBioRunner,
    RunContractError,
    RunRequest,
    RunResult,
    RunnerReceipt,
    RunnerStatus,
    assert_transition,
)


def artifact(role: str = "output") -> ArtifactRef:
    return ArtifactRef(
        artifact_id="artifact_1",
        sha256="a" * 64,
        media_type="application/json",
        role=role,
    )


def request() -> RunRequest:
    return RunRequest(
        run_id="run_1",
        workspace_id="ws_1",
        experiment_id="exp_1",
        tool_id="rnaseq.qc",
        tool_version="1.2.0",
        engine_ref="nextflow:nf-core/rnaseq@3.28.0",
        image_digest="sha256:" + "b" * 64,
        parameter_set_id="ps_1",
        parameter_version="v1",
        parameters={"qc.min_mapping_rate": 0.6},
        idempotency_key="idem_1",
    )


class BioRunContractTest(unittest.TestCase):
    def test_request_requires_idempotency_and_data_class(self) -> None:
        with self.assertRaises(RunContractError):
            RunRequest(
                run_id="r", workspace_id="w", experiment_id="e",
                tool_id="t", tool_version="1", engine_ref="x",
                image_digest="sha256:x", parameter_set_id="p",
                parameter_version="v", idempotency_key="",
            )

    def test_status_and_transition(self) -> None:
        self.assertEqual(RunnerStatus("job_1", "queued").status, "queued")
        assert_transition("queued", "running")
        with self.assertRaises(RunContractError):
            assert_transition("completed", "running")

    def test_failed_result_cannot_produce_success_artifact(self) -> None:
        with self.assertRaises(RunContractError):
            RunResult(
                runner_job_id="job_1",
                status="failed",
                artifact_refs=(artifact("output"),),
                error_code="tool_error",
            )
        result = RunResult(
            runner_job_id="job_1",
            status="failed",
            artifact_refs=(artifact("partial"),),
            error_code="tool_error",
        )
        self.assertEqual(result.error_code, "tool_error")

    def test_receipt_requires_runner_job(self) -> None:
        with self.assertRaises(RunContractError):
            RunnerReceipt("")

    def test_fixture_runner_is_idempotent(self) -> None:
        runner = FixtureBioRunner(auto_complete=True)
        receipt = runner.submit(request())
        again = runner.submit(request())
        self.assertEqual(receipt.runner_job_id, again.runner_job_id)
        self.assertEqual(runner.status(receipt.runner_job_id).status, "completed")
        self.assertEqual(runner.collect(receipt.runner_job_id).status, "completed")
        self.assertFalse(runner.cancel(receipt.runner_job_id).accepted)

    def test_fixture_cancel(self) -> None:
        runner = FixtureBioRunner(auto_complete=False)
        receipt = runner.submit(request())
        self.assertEqual(runner.cancel(receipt.runner_job_id).status, "cancelled")
        with self.assertRaises(RunContractError):
            runner.collect(receipt.runner_job_id)

    def test_migration_declares_contract_columns(self) -> None:
        text = Path("deploy/sql/106_bio_run_contract.sql").read_text(encoding="utf-8")
        for column in (
            "runner_job_id", "code_version", "image_digest",
            "parameter_version", "metrics_json", "artifact_refs",
            "error_code", "correlation_id",
        ):
            self.assertIn(column, text)


if __name__ == "__main__":
    unittest.main()
