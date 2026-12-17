"""Offline HPC retry smoke.

Uses a temporary job root, an in-memory Operation registry and a fake scheduler.
It never connects to PostgreSQL or submits a real Slurm/TES job.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.runtime.bio_runner import RunRequest  # noqa: E402
from services.runtime.hpc_runner import HpcBioRunner, HpcConfig  # noqa: E402


class _Scheduler:
    kind = "slurm"

    def __init__(self) -> None:
        self.jobs: list[dict[str, Any]] = []

    def submit(self, job: dict[str, Any]) -> str:
        self.jobs.append(job)
        return "sched_smoke"

    def find(self, job_name: str) -> str:
        return ""


class _Operations:
    def __init__(self) -> None:
        self.value = {
            "operation_id": "op_smoke", "status": "failed", "receipt_json": {},
            "effect_class": "external_side_effect", "idempotency_key": "idem_smoke",
            "retry_count": 0,
        }

    def create_or_get(self, workspace_id: str, actor: str, payload: dict[str, Any]):
        return {"operation": self.value, "created": False}

    def retry(self, workspace_id: str, operation_id: str):
        self.value["status"] = "requested"
        self.value["receipt_json"] = {}
        self.value["retry_count"] = int(self.value.get("retry_count") or 0) + 1
        return self.value

    def mark(self, workspace_id, operation_id, status, *, receipt=None, external_operation_id=""):
        self.value["status"] = status
        if receipt is not None:
            self.value["receipt_json"] = receipt
            self.value["external_operation_id"] = external_operation_id
        return self.value


def _request() -> RunRequest:
    return RunRequest(
        run_id="run_smoke", workspace_id="ws_smoke", experiment_id="exp_smoke",
        tool_id="smoke", tool_version="1.0.0", engine_ref="nextflow:smoke@1.0.0",
        image_digest="sha256:" + "a" * 64, container_image="smoke@sha256:" + "a" * 64,
        parameter_set_id="ps_smoke", parameter_version="v1", parameters={"ok": True},
        idempotency_key="idem_smoke", correlation_id="corr_smoke",
    )


def run_smoke() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        scheduler = _Scheduler()
        operations = _Operations()
        runner = HpcBioRunner(HpcConfig(
            job_root=tmp, scheduler=scheduler, operations=operations,
        ))
        request = _request()
        job_id = runner._job_id(request)
        old = Path(tmp) / job_id
        old.mkdir()
        (old / "job.json").write_text(
            json.dumps({"job_id": job_id, "scheduler_job_id": "sched_old"}),
            encoding="utf-8",
        )
        operations.retry("ws_smoke", "op_smoke")
        receipt = runner.submit(request)
        new_job = json.loads((old / "job.json").read_text(encoding="utf-8"))
        checks = {
            "operation_committed": operations.value["status"] == "committed",
            "scheduler_submitted_once": len(scheduler.jobs) == 1,
            "new_job_id": new_job.get("scheduler_job_id") == "sched_smoke",
            "receipt_written": operations.value["receipt_json"].get("runner_job_id") == job_id,
            "old_attempt_archived": (Path(tmp) / f"{job_id}.attempt1" / "job.json").is_file(),
            "retry_count_incremented": operations.value.get("retry_count") == 1,
            "receipt_returned": receipt.runner_job_id == job_id,
        }
        return {"ok": all(checks.values()), "job_id": job_id, "checks": checks}


def main() -> int:
    report = run_smoke()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
