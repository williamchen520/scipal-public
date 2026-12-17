"""B3: HPC BioRunner adapters (Slurm and TES)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from services.runtime.bio_runner import RunRequest
from services.runtime.hpc_runner import (
    HpcBioRunner,
    HpcConfig,
    HpcError,
    HpcUnknownOutcomeError,
    SlurmScheduler,
    TesScheduler,
    _status,
)
from services.scheduler.retry import classify_task_error


def request():
    return RunRequest(
        run_id="run_1", workspace_id="ws_1", experiment_id="exp_1",
        tool_id="rnaseq.qc", tool_version="1.0.0", engine_ref="nextflow:nf-core/rnaseq@3.28.0",
        image_digest="sha256:" + "a" * 64, container_image="registry.example/rnaseq@sha256:" + "a" * 64,
        parameter_set_id="ps_1", parameter_version="v1", parameters={"qc": True},
        idempotency_key="idem_1", correlation_id="corr_1",
    )


class FakeScheduler:
    kind = "slurm"
    def __init__(self):
        self.jobs = {}
        self.state = "running"
        self.cancelled = []
        self.found = None
        self.fail_submit = False
    def submit(self, job):
        if self.fail_submit:
            raise HpcError("submit timed out")
        self.jobs["sched_1"] = job
        return "sched_1"
    def status(self, scheduler_job_id):
        return self.state
    def cancel(self, scheduler_job_id):
        self.cancelled.append(scheduler_job_id)
    def find(self, job_name):
        return self.found


class FakeOperationRegistry:
    def __init__(self):
        self.operations = {}

    def create_or_get(self, workspace_id, actor, payload):
        key = payload["idempotency_key"]
        if key not in self.operations:
            self.operations[key] = {
                "operation_id": "op_1",
                "status": "requested",
                "receipt_json": {},
                "effect_class": payload["effect_class"],
                "idempotency_key": key,
            }
        return {"operation": self.operations[key], "created": True}

    def mark(self, workspace_id, operation_id, status, *, receipt=None, external_operation_id=""):
        operation = next(item for item in self.operations.values()
                         if item["operation_id"] == operation_id)
        operation["status"] = status
        if receipt is not None:
            operation["receipt_json"] = receipt
            operation["external_operation_id"] = external_operation_id
        return operation

    def retry(self, workspace_id, operation_id):
        operation = next(item for item in self.operations.values()
                         if item["operation_id"] == operation_id)
        operation["status"] = "requested"
        operation["receipt_json"] = {}
        operation["external_operation_id"] = ""
        operation["retry_count"] = int(operation.get("retry_count") or 0) + 1
        return operation


class SlurmSchedulerTest(unittest.TestCase):
    def test_submit_status_cancel(self):
        calls = []
        def run(command):
            calls.append(command)
            if command[0] == "sbatch":
                return 0, "123;cluster\n", ""
            if command[0] == "squeue":
                return 0, "RUNNING\n", ""
            if command[0] == "sacct":
                return 0, "COMPLETED\n", ""
            return 0, "", ""
        scheduler = SlurmScheduler(run_command=run)
        self.assertEqual(scheduler.submit({"script_path": "run.sh"}), "123")
        self.assertEqual(scheduler.status("123"), "running")
        scheduler.cancel("123")
        self.assertEqual(calls[-1][0], "scancel")

    def test_sbatch_failure(self):
        scheduler = SlurmScheduler(run_command=lambda command: (1, "", "boom"))
        with self.assertRaises(HpcError):
            scheduler.submit({"script_path": "run.sh"})

    def test_find_by_name(self):
        calls = []
        def run(command):
            calls.append(command)
            if command[0] == "squeue":
                return 0, "123\n", ""
            return 1, "", ""
        scheduler = SlurmScheduler(run_command=run)
        self.assertEqual(scheduler.find("hpc_job"), "123")
        self.assertIn("-n", calls[0])


class TesSchedulerTest(unittest.TestCase):
    def test_submit_status_cancel(self):
        calls = []
        def post(path, payload):
            calls.append(("POST", path, payload))
            return {"id": "task_1"}
        def get(path):
            calls.append(("GET", path))
            return {"state": "COMPLETE"}
        scheduler = TesScheduler("http://tes", post=post, get=get)
        self.assertEqual(scheduler.submit({"job_id": "j1", "command": ["nextflow", "run", "x"], "image": "img"}), "task_1")
        self.assertEqual(scheduler.status("task_1"), "completed")
        scheduler.cancel("task_1")
        self.assertEqual(calls[-1][0], "POST")

    def test_submit_requires_command_and_image(self):
        with self.assertRaises(HpcError):
            TesScheduler("http://tes").submit({"job_id": "j1"})


class HpcBioRunnerTest(unittest.TestCase):
    def test_status_mapping(self):
        self.assertEqual(_status("PENDING"), "queued")
        self.assertEqual(_status("RUNNING"), "running")
        self.assertEqual(_status("COMPLETED"), "completed")
        self.assertEqual(_status("CANCELLED"), "cancelled")
        self.assertEqual(_status("OUT_OF_MEMORY"), "failed")
        self.assertEqual(_status("EXECUTOR_ERROR"), "failed")

    def test_submit_status_collect_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            scheduler = FakeScheduler()
            runner = HpcBioRunner(HpcConfig(job_root=tmp, scheduler=scheduler, artifact_sink=lambda *a: None))
            receipt = runner.submit(request())
            job_id = receipt.runner_job_id
            self.assertEqual(runner.status(job_id).status, "running")
            directory = Path(tmp) / job_id
            self.assertTrue((directory / "job.json").is_file())
            self.assertTrue((directory / "run.sh").is_file())
            (directory / "result.json").write_text(json.dumps({
                "status": "completed", "actual": {"qc": True}, "metrics": {"mapping_rate": 0.91},
                "artifacts": [{"path": "qc.txt", "media_type": "text/plain", "role": "output"}],
            }), encoding="utf-8")
            (directory / "qc.txt").write_text("ok", encoding="utf-8")
            scheduler.state = "completed"
            self.assertEqual(runner.status(job_id).status, "completed")
            result = runner.collect(job_id)
            self.assertEqual(result.metrics["mapping_rate"], 0.91)
            self.assertEqual(result.artifact_refs[0].role, "output")
            cancelled = runner.cancel(job_id)
            self.assertEqual(cancelled.status, "completed")

    def test_cancel_running_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            scheduler = FakeScheduler()
            runner = HpcBioRunner(HpcConfig(job_root=tmp, scheduler=scheduler))
            receipt = runner.submit(request())
            self.assertEqual(runner.status(receipt.runner_job_id).status, "running")
            result = runner.cancel(receipt.runner_job_id)
            self.assertEqual(result.status, "cancelled")
            self.assertEqual(scheduler.cancelled, ["sched_1"])

    def test_operation_reserved_and_committed(self):
        with tempfile.TemporaryDirectory() as tmp:
            scheduler = FakeScheduler()
            operations = FakeOperationRegistry()
            runner = HpcBioRunner(HpcConfig(
                job_root=tmp, scheduler=scheduler, operations=operations,
            ))
            receipt = runner.submit(request())
            operation = operations.operations["idem_1"]
            self.assertEqual(receipt.runner_job_id, runner._job_id(request()))
            self.assertEqual(operation["status"], "committed")
            self.assertEqual(operation["receipt_json"]["runner_job_id"], receipt.runner_job_id)
            self.assertEqual(len(scheduler.jobs), 1)
            # A retry returns the persisted receipt and does not submit again.
            again = runner.submit(request())
            self.assertEqual(again.runner_job_id, receipt.runner_job_id)
            self.assertEqual(len(scheduler.jobs), 1)

    def test_unknown_submit_marks_operation_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            scheduler = FakeScheduler()
            scheduler.fail_submit = True
            operations = FakeOperationRegistry()
            runner = HpcBioRunner(HpcConfig(
                job_root=tmp, scheduler=scheduler, operations=operations,
            ))
            with self.assertRaises(HpcUnknownOutcomeError):
                runner.submit(request())
            self.assertEqual(operations.operations["idem_1"]["status"], "unknown_outcome")

    def test_retry_archives_old_attempt_and_resubmits(self):
        with tempfile.TemporaryDirectory() as tmp:
            scheduler = FakeScheduler()
            operations = FakeOperationRegistry()
            runner = HpcBioRunner(HpcConfig(
                job_root=tmp, scheduler=scheduler, operations=operations,
            ))
            job_id = runner._job_id(request())
            old_directory = Path(tmp) / job_id
            old_directory.mkdir()
            (old_directory / "job.json").write_text(
                json.dumps({"job_id": job_id, "scheduler_job_id": "sched_old"}),
                encoding="utf-8",
            )
            operations.operations["idem_1"] = {
                "operation_id": "op_1", "status": "failed", "receipt_json": {},
                "effect_class": "external_side_effect", "idempotency_key": "idem_1",
                "retry_count": 0,
            }
            operations.retry("ws_1", "op_1")
            receipt = runner.submit(request())
            self.assertEqual(receipt.runner_job_id, job_id)
            self.assertEqual(
                operations.operations["idem_1"]["status"], "committed",
            )
            self.assertTrue((Path(tmp) / f"{job_id}.attempt1" / "job.json").is_file())
            new_job = json.loads((old_directory / "job.json").read_text(encoding="utf-8"))
            self.assertEqual(new_job["scheduler_job_id"], "sched_1")
            self.assertEqual(len(scheduler.jobs), 1)

    def test_retry_smoke_script(self):
        from scripts.hpc_retry_smoke import run_smoke

        report = run_smoke()
        self.assertTrue(report["ok"], report)

    def test_submit_failure_recovers_found_scheduler_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            scheduler = FakeScheduler()
            scheduler.fail_submit = True
            scheduler.found = "sched_recovered"
            operations = FakeOperationRegistry()
            runner = HpcBioRunner(HpcConfig(
                job_root=tmp, scheduler=scheduler, operations=operations,
            ))
            receipt = runner.submit(request())
            self.assertEqual(receipt.runner_job_id, runner._job_id(request()))
            job = json.loads(
                (Path(tmp) / receipt.runner_job_id / "job.json").read_text(encoding="utf-8")
            )
            self.assertEqual(job["scheduler_job_id"], "sched_recovered")
            self.assertEqual(operations.operations["idem_1"]["status"], "committed")

    def test_unknown_outcome_error_is_classified(self):
        self.assertEqual(classify_task_error(HpcUnknownOutcomeError("unknown")), "unknown_outcome")


if __name__ == "__main__":
    unittest.main()
