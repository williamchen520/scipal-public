#!/usr/bin/env python3
"""Run env-gated real Docker materialization goldens and write a JSON report."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent

SUITES: dict[str, dict[str, str]] = {
    "packaging": {
        "env_var": "SCIPAL_H57_GOLDENS",
        "test_target": (
            "tests.test_code_materialization_goldens."
            "PartialEditGoldenIntegrationTests"
        ),
        "image": "scipal-app:latest",
    },
    "scanpy": {
        "env_var": "SCIPAL_BIO_GOLDENS",
        "test_target": (
            "tests.test_code_materialization_bio_goldens."
            "BioPartialEditGoldenIntegrationTests"
        ),
        "image": "scipal-bio-goldens:scanpy-1.12.5",
    },
    "anndata": {
        "env_var": "SCIPAL_ANNDATA_GOLDENS",
        "test_target": (
            "tests.test_code_materialization_anndata_goldens."
            "AnndataPartialEditGoldenIntegrationTests"
        ),
        "image": "scipal-bio-goldens:scanpy-1.12.5",
    },
    "r": {
        "env_var": "SCIPAL_R_GOLDENS",
        "test_target": (
            "tests.test_code_materialization_r_goldens."
            "RPartialEditGoldenIntegrationTests"
        ),
        "image": "scipal-r-goldens:r-4.5.0",
    },
    "r_bioc": {
        "env_var": "SCIPAL_R_BIO_GOLDENS",
        "test_target": (
            "tests.test_code_materialization_r_bioconductor_goldens."
            "RBioconductorPartialEditGoldenIntegrationTests"
        ),
        "image": "scipal-r-goldens:r-4.5.0",
    },
    "nextflow": {
        "env_var": "SCIPAL_NEXTFLOW_GOLDENS",
        "test_target": (
            "tests.test_code_materialization_nextflow_goldens."
            "NextflowPartialEditGoldenIntegrationTests"
        ),
        "image": "scipal-nextflow-goldens:nf-test-0.9.5-nxf-25.10.4",
    },
}


class DockerGoldensError(ValueError):
    def __init__(self, message: str, code: str = "docker_goldens_error") -> None:
        super().__init__(message)
        self.code = code


def select_suites(raw: str) -> list[str]:
    text = str(raw or "all").strip().lower()
    if text == "all":
        return list(SUITES)
    names = list(dict.fromkeys(
        item.strip() for item in text.split(",") if item.strip()
    ))
    if not names:
        raise DockerGoldensError("no Docker golden suites selected", "no_suites")
    unknown = [name for name in names if name not in SUITES]
    if unknown:
        raise DockerGoldensError(
            f"unknown Docker golden suites: {', '.join(unknown)}",
            "unknown_suite",
        )
    return names


def _docker_image_id(
    image: str,
    *,
    run: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> str:
    runner = run or subprocess.run
    docker = shutil.which("docker") or "docker"
    try:
        completed = runner(
            [docker, "image", "inspect", "--format", "{{.Id}}", image],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return completed.stdout.strip() if completed.returncode == 0 else ""


def _tail(text: Any, limit: int = 4000) -> str:
    value = str(text or "")
    return value[-limit:]


def run_suite(
    name: str,
    *,
    image_lookup: Callable[[str], str] | None = None,
    run: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    timeout: int = 900,
    clock: Callable[[], float] | None = None,
) -> dict[str, Any]:
    spec = SUITES[name]
    lookup = image_lookup or _docker_image_id
    runner = run or subprocess.run
    timer = clock or time.monotonic
    started = timer()
    image = spec["image"]
    image_id = lookup(image)
    base = {
        "name": name,
        "env_var": spec["env_var"],
        "test_target": spec["test_target"],
        "image": image,
        "image_id": image_id,
    }
    if not image_id:
        return {
            **base,
            "status": "blocked",
            "failure_code": "image_missing",
            "returncode": None,
            "duration_seconds": round(max(0.0, timer() - started), 2),
            "stdout_tail": "",
            "stderr_tail": f"required Docker image not found: {image}",
        }
    env = os.environ.copy()
    env[spec["env_var"]] = "1"
    env.setdefault("PYTHONUTF8", "1")
    command = [sys.executable, "-m", "unittest", spec["test_target"], "-v"]
    try:
        completed = runner(
            command,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        returncode = completed.returncode
        status = "passed" if returncode == 0 else "failed"
        failure_code = "" if returncode == 0 else "unittest_failed"
        stdout = completed.stdout
        stderr = completed.stderr
    except subprocess.TimeoutExpired as exc:
        returncode = None
        status = "failed"
        failure_code = "timeout"
        stdout = exc.stdout
        stderr = exc.stderr or f"suite timed out after {timeout}s"
    return {
        **base,
        "status": status,
        "failure_code": failure_code,
        "returncode": returncode,
        "duration_seconds": round(max(0.0, timer() - started), 2),
        "stdout_tail": _tail(stdout),
        "stderr_tail": _tail(stderr),
    }


def run_docker_goldens(
    suites: list[str],
    *,
    output: str | Path | None = None,
    timeout: int = 900,
    image_lookup: Callable[[str], str] | None = None,
    run: Callable[..., subprocess.CompletedProcess[str]] | None = None,
    clock: Callable[[], float] | None = None,
) -> dict[str, Any]:
    for name in suites:
        if name not in SUITES:
            raise DockerGoldensError(f"unknown suite: {name}", "unknown_suite")
    rows = [
        run_suite(
            name,
            image_lookup=image_lookup,
            run=run,
            timeout=timeout,
            clock=clock,
        )
        for name in suites
    ]
    report = {
        "schema": "scipal.docker_goldens_schedule.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "passed" if all(row["status"] == "passed" for row in rows) else "failed",
        "requested_suites": list(suites),
        "suites": rows,
    }
    if output is not None:
        destination = Path(output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suites", default="all", help="all or comma-separated suite names")
    parser.add_argument("--output", default="artifacts/docker-goldens-latest.json")
    parser.add_argument("--timeout", type=int, default=900, help="timeout per suite in seconds")
    args = parser.parse_args(argv)
    try:
        suites = select_suites(args.suites)
    except DockerGoldensError as exc:
        print(json.dumps({"error": str(exc), "code": exc.code}, ensure_ascii=False))
        return 2
    report = run_docker_goldens(
        suites,
        output=args.output,
        timeout=args.timeout,
    )
    print(json.dumps({
        "status": report["status"],
        "suites": [
            {
                "name": row["name"],
                "status": row["status"],
                "failure_code": row["failure_code"],
                "duration_seconds": row["duration_seconds"],
            }
            for row in report["suites"]
        ],
        "output": args.output,
    }, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
