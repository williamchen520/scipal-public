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


class HpcError(ValueError):
    pass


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


@dataclass
class HpcConfig:
    job_root: str
    scheduler: HpcScheduler
    nextflow_bin: str = "nextflow"
    work_dir: str = ""
    artifact_sink: Callable[[str, bytes, str], Any] | None = None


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

    def submit(self, request: RunRequest) -> RunnerReceipt:
        job_id = self._job_id(request)
        directory = self._dir(job_id)
        try:
            directory.mkdir(parents=False, exist_ok=False)
        except FileExistsError:
            if (directory / "job.json").is_file():
                job = json.loads((directory / "job.json").read_text(encoding="utf-8"))
                return RunnerReceipt(runner_job_id=job_id, status=str(job.get("status") or "queued"))
            raise RunContractError("incomplete runner job directory")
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
        scheduler_job_id = self.config.scheduler.submit({
            "job_id": job_id, "job_dir": str(directory), "script_path": str(script),
            "command": command, "image": request.container_image,
        })
        job = {
            "job_id": job_id, "run_id": request.run_id, "scheduler": self.config.scheduler.kind,
            "scheduler_job_id": scheduler_job_id, "status": "queued", "command": command,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        self._write_job(job_id, job)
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
