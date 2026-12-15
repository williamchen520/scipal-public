"""P1-3: Nextflow adapter and durable process launcher."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from services.runtime import process_job
from services.runtime.nextflow_runner import (
    NextflowBioRunner,
    NextflowConfig,
    build_command,
    parse_engine_ref,
)
from services.runtime.bio_runner import RunContractError


class NextflowRunnerTest(unittest.TestCase):
    def test_parse_engine_ref(self):
        self.assertEqual(parse_engine_ref("nextflow:nf-core/rnaseq@3.28.0"), ("nf-core/rnaseq", "3.28.0"))
        with self.assertRaises(RunContractError):
            parse_engine_ref("tes:foo")

    def test_build_command(self):
        command = build_command(
            "nextflow:nf-core/rnaseq@3.28.0", "nf_1", "params.json", "work", "nextflow",
            "registry.example/rnaseq@sha256:" + "a" * 64,
        )
        self.assertEqual(command[:3], ["nextflow", "run", "nf-core/rnaseq"])
        self.assertIn("-r", command)
        self.assertIn("3.28.0", command)
        self.assertIn("-with-docker", command)

    def test_submit_writes_job_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = SimpleNamespace(pid=123)
            spawn = mock.Mock(return_value=fake)
            runner = NextflowBioRunner(NextflowConfig(job_root=tmp, spawn=spawn))
            receipt = runner.submit(_request())
            again = runner.submit(_request())
            self.assertTrue(receipt.runner_job_id.startswith("nf_"))
            self.assertEqual(receipt.runner_job_id, again.runner_job_id)
            self.assertEqual(runner.status(receipt.runner_job_id).status, "queued")
            spawn.assert_called_once()

    def test_process_job_success_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "job"
            directory.mkdir()
            (directory / "job.json").write_text(json.dumps({
                "command": [sys.executable, "-c", "print('ok')"],
                "status": "queued",
            }), encoding="utf-8")
            self.assertEqual(process_job.run_job(directory), 0)
            self.assertEqual(json.loads((directory / "job.json").read_text())["status"], "completed")

            (directory / "job.json").write_text(json.dumps({
                "command": [sys.executable, "-c", "raise SystemExit(2)"],
                "status": "queued",
            }), encoding="utf-8")
            failed = Path(tmp) / "failed"
            failed.mkdir()
            (failed / "job.json").write_text(json.dumps({
                "command": [sys.executable, "-c", "raise SystemExit(2)"],
                "status": "queued",
            }), encoding="utf-8")
            self.assertEqual(process_job.run_job(failed), 2)
            result = json.loads((failed / "result.json").read_text())
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["error_code"], "tool_error")


def _request():
    from services.runtime.bio_runner import RunRequest
    return RunRequest(
        run_id="run_1", workspace_id="ws_1", experiment_id="exp_1",
        tool_id="rnaseq.qc", tool_version="1.2.0",
        engine_ref="nextflow:nf-core/rnaseq@3.28.0",
        image_digest="sha256:" + "a" * 64,
        container_image="registry.example/rnaseq@sha256:" + "a" * 64,
        parameter_set_id="ps_1", parameter_version="v1",
        parameters={"qc": True}, idempotency_key="idem_1",
    )


if __name__ == "__main__":
    unittest.main()
