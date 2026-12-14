"""Execute one persisted runner job directory (P1-3).

The launcher is intentionally standalone: it uses only stdlib so it can keep
running after the web process exits. It writes status and result files; the
adapter never depends on an in-memory Popen object.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path


def _write(path: Path, value: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def run_job(job_dir: str | Path) -> int:
    directory = Path(job_dir)
    job_path = directory / "job.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    command = [str(item) for item in job.get("command") or []]
    if not command:
        raise ValueError("job command is empty")
    job["status"] = "running"
    job["pid"] = int(os.getpid())
    job["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _write(job_path, job)
    log_path = directory / "runner.log"
    try:
        with log_path.open("ab") as log:
            process = subprocess.run(command, cwd=str(directory), stdout=log, stderr=subprocess.STDOUT)
        returncode = int(process.returncode)
    except Exception as exc:  # noqa: BLE001
        returncode = 127
        job["error_message"] = str(exc)[:500]
    job["status"] = "completed" if returncode == 0 else "failed"
    job["exit_code"] = returncode
    job["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _write(job_path, job)
    result_path = directory / "result.json"
    if not result_path.exists():
        result = {
            "status": job["status"],
            "actual": {"exit_code": returncode},
            "metrics": {},
            "artifact_refs": [],
            "error_code": "" if returncode == 0 else "tool_error",
            "error_message": job.get("error_message") or ("" if returncode == 0 else f"exit code {returncode}"),
        }
        _write(result_path, result)
    return returncode


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: process_job.py <job_dir>")
    raise SystemExit(run_job(sys.argv[1]))
