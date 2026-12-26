#!/usr/bin/env python3
"""Compatibility wrapper: canonical test runner plus Rule 4 stop-loss guard."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.quality.stop_loss import StopLossGuard, StopLossTriggered


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", default="unit", choices=("unit", "env", "env-pg", "env-runtime", "env-os", "e2e", "perf-eval"))
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--env-file", default="")
    parser.add_argument("--state-file", default=str(ROOT / "logs" / "stop_loss_state.json"))
    parser.add_argument("--limit", type=int, default=2)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="scipal-guarded-") as tmp:
        results = Path(tmp) / "results.json"
        duration = Path(tmp) / "duration.json"
        command = [
            sys.executable,
            str(ROOT / "scripts" / "run_tests.py"),
            "--suite",
            args.suite,
            "--pattern",
            args.pattern,
            "--results",
            str(results),
            "--output",
            str(duration),
            "--log",
            str(Path(tmp) / "run.log"),
        ]
        if args.env_file:
            command.extend(["--env-file", args.env_file])
        proc = subprocess.run(command, cwd=ROOT)
        if not results.is_file():
            return proc.returncode
        data = json.loads(results.read_text(encoding="utf-8"))
        guard = StopLossGuard(args.state_file, limit=args.limit)
        for test in data.get("tests") or []:
            test_id = str(test.get("id") or "")
            status = str(test.get("status") or "")
            if not test_id or status == "skip":
                continue
            try:
                guard.record_test(test_id, status == "pass")
            except StopLossTriggered as exc:
                print(str(exc), flush=True)
                print(f"RULE_VIOLATION: 规则 4 — {test_id} 连续 {exc.count} 次失败", flush=True)
                return 2
        return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
