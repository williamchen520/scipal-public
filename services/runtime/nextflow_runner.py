"""Nextflow CLI adapter for BioRunnerPort (P1-3).

A submit creates a durable job directory and launches process_job.py. Status,
collect, and cancel read/update only that directory, so a worker restart does
not lose an in-flight job.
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
from typing import Any, Callable

from services.agents.contracts import ArtifactRef
from services.runtime.artifact_manifest import collect_manifest_artifacts
from services.runtime.bio_runner import (
    RUN_STATUSES,
    RunContractError,
    RunRequest,
    RunResult,
    RunnerReceipt,
    RunnerStatus,
)


def parse_engine_ref(engine_ref: str) -> tuple[str, str]:
    value = str(engine_ref or "").strip()
    if not value.startswith("nextflow:"):
        raise RunContractError("engine_ref must start with nextflow:")
    pipeline, _, revision = value[len("nextflow:"):].partition("@")
    if not pipeline.strip():
        raise RunContractError("nextflow pipeline is required")
    return pipeline.strip(), revision.strip()


def build_command(
    engine_ref: str,
    job_id: str,
    params_path: str,
    work_dir: str,
    nextflow_bin: str = "nextflow",
    container_image: str = "",
) -> list[str]:
    pipeline, revision = parse_engine_ref(engine_ref)
    command = [nextflow_bin, "run", pipeline]
    if revision:
        command += ["-r", revision]
    if container_image:
        command += ["-with-docker", container_image]
    command += ["-name", job_id, "-params-file", params_path, "-work-dir", work_dir, "-ansi-log", "false"]
    return command


@dataclass(frozen=True)
class NextflowConfig:
    job_root: str
    nextflow_bin: str = "nextflow"
    work_dir: str = ""
    spawn: Callable[..., Any] = subprocess.Popen
    artifact_sink: Callable[[str, bytes, str], Any] | None = None


class NextflowBioRunner:
    kind = "nextflow"

    def __init__(self, config: NextflowConfig) -> None:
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

    def _job_id(self, request: RunRequest) -> str:
        raw = f"{request.workspace_id}:{request.idempotency_key}".encode("utf-8")
        return "nf_" + hashlib.sha256(raw).hexdigest()[:16]

    def submit(self, request: RunRequest) -> RunnerReceipt:
        job_id = self._job_id(request)
        directory = self._dir(job_id)
        try:
            directory.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            existing = directory / "job.json"
            if existing.is_file():
                status = json.loads(existing.read_text(encoding="utf-8")).get("status") or "queued"
                return RunnerReceipt(runner_job_id=job_id, accepted=True, status=str(status))
            raise RunContractError("incomplete runner job directory")
        (directory / "request.json").write_text(
            json.dumps(request.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        params_path = directory / "params.json"
        params_path.write_text(json.dumps(request.parameters, ensure_ascii=False, indent=2), encoding="utf-8")
        work_dir = self.config.work_dir or str(directory / "work")
        if not request.container_image:
            raise RunContractError("container_image is required for Nextflow")
        command = build_command(
            request.engine_ref, job_id, str(params_path), work_dir,
            self.config.nextflow_bin, request.container_image,
        )
        job = {
            "job_id": job_id,
            "run_id": request.run_id,
            "engine_ref": request.engine_ref,
            "command": command,
            "cwd": str(directory),
            "status": "queued",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        (directory / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
        process = self.config.spawn(
            [sys.executable, str(Path(__file__).with_name("process_job.py")), str(directory)],
            cwd=directory,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return RunnerReceipt(runner_job_id=job_id, accepted=True, status="running")

    def status(self, runner_job_id: str) -> RunnerStatus:
        job = self._read_job(runner_job_id)
        status = str(job.get("status") or "failed")
        if status not in RUN_STATUSES:
            status = "failed"
        return RunnerStatus(runner_job_id=runner_job_id, status=status, phase="execution")

    def collect(self, runner_job_id: str) -> RunResult:
        job = self._read_job(runner_job_id)
        status = str(job.get("status") or "failed")
        result_path = self._dir(runner_job_id) / "result.json"
        payload = json.loads(result_path.read_text(encoding="utf-8")) if result_path.is_file() else {}
        if "artifacts" in payload:
            sink = self.config.artifact_sink
            if sink is None:
                from services.artifacts.store import put as sink
            refs = collect_manifest_artifacts(self._dir(runner_job_id), payload, sink)
        else:
            refs = tuple(
                ArtifactRef(
                    artifact_id=str(item.get("artifact_id") or ""),
                    sha256=str(item.get("sha256") or ""),
                    media_type=str(item.get("media_type") or ""),
                    role=str(item.get("role") or "output"),
                )
                for item in (payload.get("artifact_refs") or [])
                if isinstance(item, dict)
            )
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
            return RunnerReceipt(runner_job_id=runner_job_id, accepted=False, status=str(job.get("status")))
        pid = int(job.get("pid") or 0)
        if pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except (ProcessLookupError, OSError):
                pass
        job["status"] = "cancelled"
        (self._dir(runner_job_id) / "job.json").write_text(
            json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return RunnerReceipt(runner_job_id=runner_job_id, accepted=True, status="cancelled")
