#!/usr/bin/env python3
"""Advance one local Scanpy run until the next human gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.runtime.scanpy_runner import ScanpyLocalRunner, ScanpyRunCoordinator
from services.runtime.scanpy_workflow import pbmc3k_contract


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--data-path", required=True)
    parser.add_argument("--work-root", required=True)
    parser.add_argument("--python", required=True, help="dedicated Scanpy Python executable")
    parser.add_argument("--step-script", default=str(ROOT / "scripts" / "scanpy_pbmc3k_step.py"))
    parser.add_argument("--storage-site-id", default="")
    args = parser.parse_args()
    runner = ScanpyLocalRunner(args.python, args.step_script, args.work_root)
    coordinator = ScanpyRunCoordinator(runner)
    result = coordinator.advance(
        args.workspace, args.run_id, pbmc3k_contract(), args.data_path,
        storage_site_id=args.storage_site_id,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") in {"completed", "awaiting_approval"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
