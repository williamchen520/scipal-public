"""K4.3: local CLI/Python entrypoint adapter runner.

No shell string: entrypoint is an explicit argv[0] (or python script), and
parameters are passed as a JSON file. A wrapper can write result.json with
status/actual/metrics/artifact_refs.
"""

from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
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


@dataclass
class EntrypointConfig:
    entrypoint: str
    adapter: str
    job_root: str
    python_executable: str = sys.executable


class EntrypointBioRunner:
    kind = "entrypoint"

    def __init__(self, config: EntrypointConfig, *, spawn: Any = subprocess.Popen) -> None:
        if config.adapter not in {"python", "cli"}:
            raise RunContractError("entrypoint adapter must be python or cli")
        if not str(config.entrypoint or "").strip():
            raise RunContractError("entrypoint is required")
        self.config = config
        self.spawn = spawn
        self._processes: dict[str, Any] = {}
        self.root = Path(config.job_root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _dir(self, job_id: str) -> Path:
        if not job_id or "/" in job_id or "\\" in job_id or job_id in {".", ".."}:
            raise RunContractError("invalid runner_job_id")
        return self.root / job_id

    def _job_id(self, request: RunRequest) -> str:
        raw = f"{request.workspace_id}:{request.idempotency_key}".encode("utf-8")
        return "ep_" + hashlib.sha256(raw).hexdigest()[:16]

    def command(self, params_path: str) -> list[str]:
        entrypoint = str(Path(self.config.entrypoint).expanduser().resolve())
        if self.config.adapter == "python":
            return [self.config.python_executable, entrypoint, "--params-file", str(params_path)]
        return [entrypoint, "--params-file", str(params_path)]

    def submit(self, request: RunRequest) -> RunnerReceipt:
        job_id = self._job_id(request)
        directory = self._dir(job_id)
        try:
            directory.mkdir(parents=False, exist_ok=False)
        except FileExistsError:
            existing = directory / "job.json"
            if existing.is_file():
                return RunnerReceipt(runner_job_id=job_id, status=str(json.loads(existing.read_text(encoding="utf-8")).get("status") or "running"))
            raise RunContractError("incomplete runner job directory")
        (directory / "request.json").write_text(json.dumps(request.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        params_path = directory / "params.json"
        params_path.write_text(json.dumps(request.parameters, ensure_ascii=False, indent=2), encoding="utf-8")
        command = self.command(str(params_path))
        log = (directory / "runner.log").open("wb")
        try:
            process = self.spawn(
                command, cwd=str(directory), stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        finally:
            log.close()
        self._processes[job_id] = process
        job = {
            "job_id": job_id, "run_id": request.run_id, "pid": process.pid,
            "status": "running", "command": command,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        (directory / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
        return RunnerReceipt(runner_job_id=job_id, status="running")

    def status(self, runner_job_id: str) -> RunnerStatus:
        directory = self._dir(runner_job_id)
        result_path = directory / "result.json"
        job_path = directory / "job.json"
        if not job_path.is_file():
            raise RunContractError(f"runner job not found: {runner_job_id}")
        job = json.loads(job_path.read_text(encoding="utf-8"))
        if result_path.is_file():
            process = self._processes.get(runner_job_id)
            if process is not None:
                try:
                    process.wait(timeout=2)
                except Exception:
                    process.poll()
            result = json.loads(result_path.read_text(encoding="utf-8"))
            value = str(result.get("status") or "failed")
            if value in {"completed", "failed", "cancelled"}:
                job["status"] = value
                job_path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
                return RunnerStatus(runner_job_id=runner_job_id, status=value)
        return RunnerStatus(runner_job_id=runner_job_id, status=str(job.get("status") or "running"))

    def collect(self, runner_job_id: str) -> RunResult:
        directory = self._dir(runner_job_id)
        result_path = directory / "result.json"
        if not result_path.is_file():
            raise RunContractError("runner result is missing")
        payload = json.loads(result_path.read_text(encoding="utf-8"))
        status = str(payload.get("status") or "failed")
        refs = tuple(
            ArtifactRef(
                artifact_id=str(item.get("artifact_id") or ""),
                sha256=str(item.get("sha256") or ""),
                media_type=str(item.get("media_type") or ""),
                role=str(item.get("role") or "output"),
            )
            for item in payload.get("artifact_refs") or []
            if isinstance(item, dict)
        )
        return RunResult(
            runner_job_id=runner_job_id, status=status,
            actual=payload.get("actual") if isinstance(payload.get("actual"), dict) else {},
            metrics=payload.get("metrics") if isinstance(payload.get("metrics"), dict) else {},
            artifact_refs=refs,
            error_code=str(payload.get("error_code") or ""),
            error_message=str(payload.get("error_message") or ""),
        )

    def cancel(self, runner_job_id: str) -> RunnerReceipt:
        directory = self._dir(runner_job_id)
        job_path = directory / "job.json"
        if not job_path.is_file():
            raise RunContractError("runner job not found")
        job = json.loads(job_path.read_text(encoding="utf-8"))
        if job.get("status") in {"completed", "failed", "cancelled"}:
            return RunnerReceipt(runner_job_id=runner_job_id, accepted=False, status=str(job["status"]))
        pid = int(job.get("pid") or 0)
        if pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except (ProcessLookupError, OSError):
                pass
        job["status"] = "cancelled"
        job_path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
        return RunnerReceipt(runner_job_id=runner_job_id, status="cancelled")
