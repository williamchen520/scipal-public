#!/usr/bin/env python3
"""T5 explicit environment-suite entry point.

Unlike the default unit gate, this command must be invoked deliberately with
an environment file. It delegates discovery, isolation, and resource control to
scripts/run_tests.py.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

MANIFEST = ROOT / "tests" / "test_suites.json"
ENV_SUITES = ("env", "env-pg", "env-runtime", "env-os", "e2e", "perf-eval")


def _entries(suite: str) -> list[dict]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries = manifest.get("env_gated") or []
    if suite == "env":
        return entries
    return [entry for entry in entries if entry.get("suite") == suite]


def _print_list(suite: str) -> int:
    entries = _entries(suite)
    for entry in entries:
        print(f"{entry.get('suite')}\t{entry.get('id')}")
    print(f"ENV_SUITE_LIST suite={suite} count={len(entries)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", default="env", choices=ENV_SUITES)
    parser.add_argument("--env-file", default="")
    parser.add_argument("--pattern", default="")
    parser.add_argument("--list", action="store_true", help="list selected env-gated tests")
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--timeout", type=float, default=0)
    parser.add_argument("--lock", action="store_true")
    parser.add_argument("--results", default="artifacts/env-suite-results.json")
    parser.add_argument("--output", default="artifacts/env-suite-duration.json")
    args = parser.parse_args()

    if args.list:
        return _print_list(args.suite)
    if not args.env_file:
        print(json.dumps({"ok": False, "error": "--env-file is required for env-suite execution"}))
        return 2

    command = [
        sys.executable,
        str(ROOT / "scripts" / "run_tests.py"),
        "--suite",
        args.suite,
        "--env-file",
        args.env_file,
        "--timeout",
        str(args.timeout),
        "--output",
        args.output,
        "--results",
        args.results,
    ]
    if args.workers is not None:
        command.extend(["--workers", str(args.workers)])
    if args.pattern:
        command.extend(["--pattern", args.pattern])
    if args.lock:
        command.append("--lock")
    return subprocess.run(command, cwd=ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
