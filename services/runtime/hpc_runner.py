"""B3: HPC BioRunner adapter (Slurm and GA4GH TES).

The adapter submits an existing Nextflow command to a scheduler, tracks a
scheduler job id, and collects result.json/artifacts from the shared job
directory. It does not open an inbound server and does not own leases.
"""
from __future__ import annotations

import hashlib
import json
import shlex
import subprocess
import time
import urllib.request
from urllib.parse import quote
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from services.runtime.artifact_manifest import collect_manifest_artifacts
from services.runtime.bio_runner import (
    ArtifactRef,
    RUN_STATUSES,
    RunContractError,
    RunRequest,
    RunResult,
    RunnerReceipt,
    RunnerStatus,
)
from services.runtime.nextflow_runner import build_command
from services.runtime.operations import OperationRegistry


class HpcError(ValueError):
    pass


class HpcUnknownOutcomeError(RunContractError):
    """Scheduler submission may have reached the external queue; do not retry blindly."""

    code = "unknown_outcome"


def _status(value: str) -> str:
    state = str(value or "").strip().upper().split()[0] if str(value or "").strip() else ""
    if state in {"PENDING", "CONFIGURING", "QUEUED", "INITIALIZING", "UNKNOWN"}:
        return "queued"
    if state in {"RUNNING", "COMPLETING", "SUSPENDED", "CANCELING"}:
        return "running"
    if state in {"COMPLETED", "COMPLETE"}:
        return "completed"
    if state in {"CANCELLED", "CANCELLED+", "CANCELED"}:
        return "cancelled"
    if state in {"FAILED", "TIMEOUT", "NODE_FAIL", "OUT_OF_MEMORY", "BOOT_FAIL", "DEADLINE", "PREEMPTED", "EXECUTOR_ERROR", "SYSTEM_ERROR"}:
        return "failed"
    return "running"


class HpcScheduler:
    kind = "hpc"

    def submit(self, job: dict[str, Any]) -> str:
        raise NotImplementedError

    def status(self, scheduler_job_id: str) -> str:
        raise NotImplementedError

    def cancel(self, scheduler_job_id: str) -> None:
        raise NotImplementedError

    def find(self, job_name: str) -> str | None:
        """Return an existing external job id for a deterministic job name."""
        return None


@dataclass
class SlurmScheduler(HpcScheduler):
    sbatch_bin: str = "sbatch"
    squeue_bin: str = "squeue"
    sacct_bin: str = "sacct"
    scancel_bin: str = "scancel"
    run_command: Callable[[list[str]], tuple[int, str, str]] | None = None
    kind: str = "slurm"

    def _run(self, command: list[str]) -> tuple[int, str, str]:
        if self.run_command is not None:
            return self.run_command(command)
        result = subprocess.run(command, text=True, capture_output=True)
        return result.returncode, result.stdout, result.stderr

    def submit(self, job: dict[str, Any]) -> str:
        script = job.get("script_path")
        if not script:
            raise HpcError("Slurm job has no script")
        code, out, err = self._run([self.sbatch_bin, "--parsable", str(script)])
        if code != 0:
            raise HpcError(f"sbatch failed: {(err or out).strip()[:300]}")
        scheduler_id = (out or "").strip().splitlines()[:1]
        if not scheduler_id:
            raise HpcError("sbatch returned no job id")
        return scheduler_id[0].split(";")[0].strip()

    def find(self, job_name: str) -> str | None:
        code, out, _ = self._run([self.squeue_bin, "-h", "-n", job_name, "-o", "%i"])
        if code == 0 and str(out or "").strip():
            return str(out).strip().splitlines()[0].split()[0].strip()
        code, out, _ = self._run(
            [self.sacct_bin, "-n", "-X", "-o", "JobID", "--name", job_name]
        )
        if code == 0 and str(out or "").strip():
            return str(out).strip().splitlines()[0].split(".")[0].strip()
        return None

    def status(self, scheduler_job_id: str) -> str:
        code, out, _ = self._run([self.squeue_bin, "-h", "-j", str(scheduler_job_id), "-o", "%T"])
        if code == 0 and str(out or "").strip():
            return _status(str(out).strip().splitlines()[0])
        code, out, _ = self._run(
            [self.sacct_bin, "-j", str(scheduler_job_id), "--format=State", "-n", "--parsable2"]
        )
        if code == 0 and str(out or "").strip():
            return _status(str(out).strip().splitlines()[0])
        return "running"

    def cancel(self, scheduler_job_id: str) -> None:
        code, out, err = self._run([self.scancel_bin, str(scheduler_job_id)])
        if code != 0:
            raise HpcError(f"scancel failed: {(err or out).strip()[:300]}")


class TesScheduler(HpcScheduler):
    kind = "tes"

    def __init__(self, base_url: str, *, token: str = "", post: Callable[[str, dict], dict] | None = None,
                 get: Callable[[str], dict] | None = None) -> None:
        self.base_url = str(base_url or "").rstrip("/")
        self.token = token
        self._post = post
        self._get = get

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        url = self.base_url + path
        if method == "GET" and self._get is not None:
            return self._get(path)
        if method == "POST" and self._post is not None:
            return self._post(path, payload or {})
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.loads(response.read().decode("utf-8") or "{}")

    def submit(self, job: dict[str, Any]) -> str:
        command = [str(item) for item in job.get("command") or []]
        image = str(job.get("image") or "")
        if not command or not image:
            raise HpcError("TES job requires command and image")
        payload = {
            "name": job["job_id"],
            "executors": [{"image": image, "command": command, "workdir": job.get("job_dir", "")}],
        }
        response = self._request("POST", "/tasks", payload)
        task_id = str(response.get("id") or "").strip()
        if not task_id:
            raise HpcError("TES returned no task id")
        return task_id

    def status(self, scheduler_job_id: str) -> str:
        response = self._request("GET", f"/tasks/{scheduler_job_id}")
        return _status(str(response.get("state") or "UNKNOWN"))

    def cancel(self, scheduler_job_id: str) -> None:
        self._request("POST", f"/tasks/{scheduler_job_id}:cancel", {})

    def find(self, job_name: str) -> str | None:
        name = str(job_name or "").strip()
        if not name:
            return None
        response = self._request("GET", "/tasks?name=" + quote(name, safe=""))
        tasks = response.get("tasks") if isinstance(response, dict) else None
        for task in tasks or []:
            if isinstance(task, dict) and str(task.get("name") or "") == name:
                task_id = str(task.get("id") or "").strip()
                if task_id:
                    return task_id
        return None


@dataclass
class HpcConfig:
    job_root: str
    scheduler: HpcScheduler
    nextflow_bin: str = "nextflow"
    work_dir: str = ""
    artifact_sink: Callable[[str, bytes, str], Any] | None = None
    operations: OperationRegistry | None = None
    actor: str = "hpc-runner"


class HpcBioRunner:
    kind = "hpc"

    def __init__(self, config: HpcConfig) -> None:
        self.config = config
        self.root = Path(config.job_root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _dir(self, job_id: str) -> Path:
        if not job_id or "/" in job_id or "\\" in job_id or job_id in {".", ".."}:
            raise RunContractError("invalid runner_job_id")
        return self.root / job_id

    def _read_job(self, job_id: str) -> dict[str, Any]:
        path = self._dir(job_id) / "job.json"
        if not path.is_file():
            raise RunContractError(f"runner job not found: {job_id}")
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_job(self, job_id: str, job: dict[str, Any]) -> None:
        path = self._dir(job_id) / "job.json"
        path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")

    def _job_id(self, request: RunRequest) -> str:
        return "hpc_" + hashlib.sha256(f"{request.workspace_id}:{request.idempotency_key}".encode()).hexdigest()[:16]

    def _operation_payload(self, request: RunRequest) -> dict[str, Any]:
        raw = json.dumps(
            request.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return {
            "task_id": request.run_id,
            "attempt_id": request.correlation_id or "",
            "tool_release_id": f"{request.tool_id}@{request.tool_version}",
            "effect_class": "external_side_effect",
            "idempotency_key": request.idempotency_key,
            "input_digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
        }

    @staticmethod
    def _operation_receipt(operation: dict[str, Any]) -> RunnerReceipt | None:
        receipt = operation.get("receipt_json") or {}
        if isinstance(receipt, str):
            try:
                receipt = json.loads(receipt)
            except ValueError:
                receipt = {}
        if not isinstance(receipt, dict):
            return None
        runner_job_id = str(receipt.get("runner_job_id") or "")
        if not runner_job_id:
            return None
        status = str(receipt.get("status") or "queued")
        if status not in RUN_STATUSES:
            status = "queued"
        return RunnerReceipt(runner_job_id=runner_job_id, status=status)

    def _find_scheduler_job(self, job_id: str) -> str:
        finder = getattr(self.config.scheduler, "find", None)
        if not callable(finder):
            return ""
        try:
            return str(finder(job_id) or "")
        except Exception:  # noqa: BLE001 - lookup failure must become unknown outcome
            return ""

    def _archive_attempt_directory(self, directory: Path, retry_count: int) -> Path | None:
        if not directory.exists():
            return None
        archived = directory.with_name(f"{directory.name}.attempt{retry_count}")
        if archived.exists():
            archived = directory.with_name(
                f"{directory.name}.attempt{retry_count}.{time.time_ns()}"
            )
        directory.rename(archived)
        return archived

    def _commit_operation(
        self,
        request: RunRequest,
        operation: dict[str, Any] | None,
        job_id: str,
        scheduler_job_id: str,
    ) -> None:
        if not self.config.operations or not operation:
            return
        operation_id = str(operation.get("operation_id") or "")
        status = str(operation.get("status") or "")
        if status == "committed" or not operation_id:
            return
        if status == "requested":
            self.config.operations.mark(request.workspace_id, operation_id, "dispatched")
        receipt = {
            "runner_job_id": job_id,
            "scheduler_job_id": scheduler_job_id,
            "status": "queued",
        }
        self.config.operations.mark(
            request.workspace_id,
            operation_id,
            "committed",
            receipt=receipt,
            external_operation_id=scheduler_job_id,
        )

    def _recover_job(
        self,
        request: RunRequest,
        job_id: str,
        operation: dict[str, Any] | None = None,
    ) -> RunnerReceipt | None:
        scheduler_job_id = self._find_scheduler_job(job_id)
        if not scheduler_job_id:
            return None
        directory = self._dir(job_id)
        directory.mkdir(parents=True, exist_ok=True)
        job = {
            "job_id": job_id,
            "run_id": request.run_id,
            "scheduler": self.config.scheduler.kind,
            "scheduler_job_id": scheduler_job_id,
            "status": "queued",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        self._write_job(job_id, job)
        self._commit_operation(request, operation, job_id, scheduler_job_id)
        return RunnerReceipt(runner_job_id=job_id, status="queued")

    def submit(self, request: RunRequest) -> RunnerReceipt:
        job_id = self._job_id(request)
        directory = self._dir(job_id)
        operations = self.config.operations
        operation: dict[str, Any] | None = None
        if operations is not None:
            reserved = operations.create_or_get(
                request.workspace_id, self.config.actor, self._operation_payload(request)
            )
            operation = reserved.get("operation") or {}
            existing_receipt = self._operation_receipt(operation)
            if existing_receipt is not None:
                return existing_receipt
            status = str(operation.get("status") or "")
            if status in {"failed", "cancelled", "compensated"}:
                raise HpcError(f"scheduler operation is {status}")
            if status == "committed":
                recovered = self._recover_job(request, job_id, operation)
                if recovered is not None:
                    return recovered
                raise HpcError("committed scheduler operation has no receipt")
            if status in {"dispatched", "acknowledged", "unknown_outcome", "needs_reconcile"}:
                recovered = self._recover_job(request, job_id, operation)
                if recovered is not None:
                    return recovered
                if status in {"dispatched", "acknowledged"}:
                    operations.mark(
                        request.workspace_id, str(operation.get("operation_id") or ""),
                        "unknown_outcome",
                    )
                raise HpcUnknownOutcomeError("scheduler submission outcome is unknown")
            if status == "requested":
                retry_count = int(operation.get("retry_count") or 0)
                if retry_count > 0:
                    self._archive_attempt_directory(directory, retry_count)
                operations.mark(
                    request.workspace_id, str(operation.get("operation_id") or ""),
                    "dispatched",
                )
        try:
            directory.mkdir(parents=False, exist_ok=False)
        except FileExistsError:
            if (directory / "job.json").is_file():
                job = json.loads((directory / "job.json").read_text(encoding="utf-8"))
                self._commit_operation(
                    request, operation, job_id, str(job.get("scheduler_job_id") or "")
                )
                return RunnerReceipt(runner_job_id=job_id, status=str(job.get("status") or "queued"))
            recovered = self._recover_job(request, job_id, operation)
            if recovered is not None:
                return recovered
            if operations is not None and operation is not None:
                operations.mark(
                    request.workspace_id, str(operation.get("operation_id") or ""),
                    "unknown_outcome",
                )
            raise HpcUnknownOutcomeError("incomplete runner job directory")
        if not request.container_image:
            raise RunContractError("container_image is required for HPC")
        (directory / "request.json").write_text(json.dumps(request.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        params = directory / "params.json"
        params.write_text(json.dumps(request.parameters, ensure_ascii=False, indent=2), encoding="utf-8")
        work_dir = self.config.work_dir or str(directory / "work")
        command = build_command(
            request.engine_ref, job_id, str(params), work_dir,
            self.config.nextflow_bin, request.container_image,
        )
        script = directory / "run.sh"
        script.write_text(
            "#!/bin/bash\n#SBATCH --job-name=" + job_id + "\n"
            "#SBATCH --chdir=" + str(directory) + "\n"
            "#SBATCH --output=runner.log\n#SBATCH --error=runner.log\n"
            "set -euo pipefail\n" + shlex.join(command) + "\n",
            encoding="utf-8",
        )
        try:
            scheduler_job_id = self.config.scheduler.submit({
                "job_id": job_id, "job_dir": str(directory), "script_path": str(script),
                "command": command, "image": request.container_image,
            })
        except Exception as exc:
            recovered = self._recover_job(request, job_id, operation)
            if recovered is not None:
                return recovered
            if operations is not None and operation is not None:
                operations.mark(
                    request.workspace_id, str(operation.get("operation_id") or ""),
                    "unknown_outcome",
                )
            raise HpcUnknownOutcomeError("scheduler submission outcome is unknown") from exc
        job = {
            "job_id": job_id, "run_id": request.run_id, "scheduler": self.config.scheduler.kind,
            "scheduler_job_id": scheduler_job_id, "status": "queued", "command": command,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        self._write_job(job_id, job)
        self._commit_operation(request, operation, job_id, scheduler_job_id)
        return RunnerReceipt(runner_job_id=job_id, status="queued")

    def status(self, runner_job_id: str) -> RunnerStatus:
        job = self._read_job(runner_job_id)
        if job.get("status") not in {"completed", "failed", "cancelled"}:
            value = self.config.scheduler.status(str(job.get("scheduler_job_id") or ""))
            job["status"] = value if value in RUN_STATUSES else "failed"
            if job["status"] in {"completed", "failed", "cancelled"} and not job.get("finished_at"):
                job["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            self._write_job(runner_job_id, job)
        return RunnerStatus(runner_job_id=runner_job_id, status=str(job.get("status") or "failed"), phase="execution")

    def collect(self, runner_job_id: str) -> RunResult:
        job = self._read_job(runner_job_id)
        status = str(job.get("status") or "failed")
        result_path = self._dir(runner_job_id) / "result.json"
        payload = json.loads(result_path.read_text(encoding="utf-8")) if result_path.is_file() else {}
        refs: tuple[ArtifactRef, ...] = ()
        if "artifacts" in payload:
            sink = self.config.artifact_sink or _default_sink
            refs = collect_manifest_artifacts(self._dir(runner_job_id), payload, sink)
        return RunResult(
            runner_job_id=runner_job_id,
            status=status if status in {"completed", "failed", "cancelled"} else "failed",
            actual=payload.get("actual") if isinstance(payload.get("actual"), dict) else {},
            metrics=payload.get("metrics") if isinstance(payload.get("metrics"), dict) else {},
            artifact_refs=refs,
            error_code=str(payload.get("error_code") or ("" if status == "completed" else "unknown")),
            error_message=str(payload.get("error_message") or ""),
            started_at=str(job.get("created_at") or ""),
            finished_at=str(job.get("finished_at") or ""),
        )

    def cancel(self, runner_job_id: str) -> RunnerReceipt:
        job = self._read_job(runner_job_id)
        if job.get("status") in {"completed", "failed", "cancelled"}:
            return RunnerReceipt(runner_job_id=runner_job_id, status=str(job["status"]), accepted=False)
        self.config.scheduler.cancel(str(job.get("scheduler_job_id") or ""))
        job["status"] = "cancelled"
        job["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self._write_job(runner_job_id, job)
        return RunnerReceipt(runner_job_id=runner_job_id, status="cancelled")


def _default_sink(artifact_id: str, data: bytes, media_type: str) -> Any:
    from services.artifacts.store import put
    return put(artifact_id, data, media_type)
