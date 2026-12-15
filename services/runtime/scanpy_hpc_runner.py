"""S4.0: submit one Scanpy workflow node as an HPC scheduler job."""

from __future__ import annotations

import hashlib
import json
import shlex
import time
from pathlib import Path
from typing import Any

from services.runtime.hpc_runner import HpcScheduler
from services.runtime.scanpy_runner import ScanpyRunnerError, _sha256

TERMINAL = {"completed", "failed", "cancelled"}


class ScanpyHpcStepRunner:
    """One step = one scheduler job; output and metrics live in the job dir."""

    def __init__(self, *, scheduler: HpcScheduler, job_root: str | Path, python_executable: str | Path,
                 step_script: str | Path, container_image: str = "", poll_interval: float = 1.0,
                 timeout: float = 3600.0, sleep: Any = time.sleep) -> None:
        self.scheduler = scheduler
        self.job_root = Path(job_root).expanduser().resolve()
        self.job_root.mkdir(parents=True, exist_ok=True)
        self.python = Path(python_executable).expanduser()
        self.step_script = Path(step_script).expanduser()
        self.container_image = str(container_image or "")
        self.poll_interval = float(poll_interval)
        self.timeout = float(timeout)
        self.sleep = sleep

    def _job(self, step_id: str, node_id: str, input_path: Path, params: dict[str, Any], data_path: str | Path) -> tuple[Path, Path, Path, list[str]]:
        directory = self.job_root / step_id
        directory.mkdir(parents=True, exist_ok=True)
        output = directory / f"{step_id}.h5ad"
        metrics = directory / f"{step_id}.metrics.json"
        command = [
            str(self.python), str(self.step_script), "--step", node_id,
            "--input", str(input_path), "--output", str(output), "--metrics", str(metrics),
            "--params", json.dumps(params or {}, ensure_ascii=False),
        ]
        if data_path:
            command += ["--data-path", str(data_path)]
        script = directory / "run.sh"
        script.write_text(
            "#!/bin/bash\n#SBATCH --job-name=" + step_id + "\n"
            "#SBATCH --chdir=" + str(directory) + "\n"
            "#SBATCH --output=runner.log\n#SBATCH --error=runner.log\n"
            "set -euo pipefail\n" + shlex.join(command) + "\n",
            encoding="utf-8",
        )
        return directory, output, metrics, command

    def execute_step(self, step_id: str, input_path: str | Path, params: dict[str, Any] | None = None,
                     data_path: str | Path = "", node_id: str = "") -> dict[str, Any]:
        node = node_id or step_id
        directory, output, metrics_path, command = self._job(
            step_id, node, Path(input_path), params or {}, data_path,
        )
        job = {
            "job_id": step_id, "job_dir": str(directory), "script_path": str(directory / "run.sh"),
            "command": command, "image": self.container_image,
        }
        scheduler_id = self.scheduler.submit(job)
        status = "queued"
        deadline = time.monotonic() + self.timeout
        while True:
            status = self.scheduler.status(scheduler_id)
            if status in TERMINAL:
                break
            if time.monotonic() > deadline:
                try:
                    self.scheduler.cancel(scheduler_id)
                except Exception:
                    pass
                raise ScanpyRunnerError("HPC step timed out", "scanpy_hpc_timeout")
            self.sleep(self.poll_interval)
        if status != "completed":
            raise ScanpyRunnerError(f"HPC step ended with {status}", f"scanpy_hpc_{status}")
        if not output.exists() or not metrics_path.exists():
            raise ScanpyRunnerError("HPC step did not produce checkpoint/metrics", "scanpy_output_missing")
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        return {
            "step_id": step_id,
            "output_path": str(output),
            "metrics_path": str(metrics_path),
            "output_sha256": _sha256(output),
            "metrics": metrics,
            "artifact_refs": [{
                "artifact_id": step_id,
                "sha256": _sha256(output),
                "media_type": "application/x-h5ad",
                "role": "output",
            }],
        }
