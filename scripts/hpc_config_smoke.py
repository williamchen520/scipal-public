"""HPC configuration smoke.

Checks the configured runner, scheduler type, required scheduler binaries,
TES URL, job root and OperationRegistry without submitting any external job.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.runtime.hpc_runner import HpcBioRunner, SlurmScheduler, TesScheduler  # noqa: E402
from services.runtime.operations import OperationRegistry  # noqa: E402
from services.runtime.run_worker import configured_runner  # noqa: E402


def check_hpc_config(runner: Any | None = None) -> dict[str, Any]:
    try:
        value = runner if runner is not None else configured_runner()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "runner": "unknown", "checks": [], "error": str(exc)}
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    is_hpc = isinstance(value, HpcBioRunner)
    add("runner_kind", is_hpc, type(value).__name__)
    if not is_hpc:
        return {"ok": False, "runner": type(value).__name__, "checks": checks}

    config = value.config
    scheduler = config.scheduler
    add("operations", isinstance(config.operations, OperationRegistry),
        type(config.operations).__name__ if config.operations is not None else "missing")
    add("job_root", value.root.exists() and os.access(value.root, os.W_OK), str(value.root))
    add("scheduler_kind", str(getattr(scheduler, "kind", "")), type(scheduler).__name__)
    if isinstance(scheduler, SlurmScheduler):
        for attribute in ("sbatch_bin", "squeue_bin", "sacct_bin", "scancel_bin"):
            command = str(getattr(scheduler, attribute, ""))
            add(attribute, bool(shutil.which(command)), command)
    elif isinstance(scheduler, TesScheduler):
        parsed = urlparse(str(scheduler.base_url or ""))
        add("tes_url", parsed.scheme in {"http", "https"} and bool(parsed.netloc),
            str(scheduler.base_url or ""))
        add("tes_token", True, "configured" if scheduler.token else "not set (optional)")
    else:
        add("scheduler_supported", False, type(scheduler).__name__)
    return {
        "ok": all(item["ok"] for item in checks),
        "runner": "hpc",
        "scheduler": str(getattr(scheduler, "kind", "")),
        "job_root": str(value.root),
        "checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    parser.parse_args()
    report = check_hpc_config()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
