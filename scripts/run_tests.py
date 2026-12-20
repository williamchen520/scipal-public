#!/usr/bin/env python3
"""Run unittest and write a machine-readable duration artifact."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_LINE = re.compile(r"^(\S+) \(([^)]+)\) \.\.\. (ok|FAIL|ERROR|skipped.*)$")


def _parse_verbose(text: str) -> list[dict]:
    tests = []
    for line in text.splitlines():
        match = TEST_LINE.match(line.strip())
        if not match:
            continue
        name, module, status = match.groups()
        tests.append({
            "id": module,
            "status": "pass" if status == "ok" else "skip" if status.startswith("skipped") else "fail",
        })
    return tests


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--output", default="artifacts/test-duration.json")
    parser.add_argument("--results", default="", help="write per-test status JSON")
    parser.add_argument("--env-file", default="")
    parser.add_argument("--require-test-db", action="store_true")
    args = parser.parse_args()

    import sys as _sys

    _sys.path.insert(0, str(ROOT))
    from scripts.test_env import load_env_file, validate_env

    child_env = os.environ.copy()
    # Unit tests exercise single-user routes; auth-default tests set env explicitly.
    child_env["SCIPAL_AUTH_REQUIRED"] = "0"
    child_env["PYTHONIOENCODING"] = "utf-8"
    if args.env_file:
        child_env.update(load_env_file(args.env_file))
    if args.require_test_db:
        errors = validate_env(child_env)
        if errors:
            print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False, indent=2))
            return 2
    started = time.perf_counter()
    command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", args.pattern]
    if args.results:
        command.append("-v")
    proc = subprocess.run(
        command,
        cwd=ROOT,
        env=child_env,
        capture_output=bool(args.results),
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if args.results:
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (AttributeError, ValueError):
                pass
        sys.stdout.write(proc.stdout)
        sys.stderr.write(proc.stderr)
    code = proc.returncode
    elapsed = round(time.perf_counter() - started, 3)
    summary = (proc.stdout or "") + (proc.stderr or "")
    ran = re.search(r"^Ran (\d+) tests? in ", summary, re.MULTILINE)
    skipped = re.search(r"skipped=(\d+)", summary)
    durations = {
        "duration_seconds": elapsed,
        "status": "pass" if code == 0 else "fail",
        "pattern": args.pattern,
        "exit_code": code,
    }
    if ran:
        durations["tests_run"] = int(ran.group(1))
    if skipped:
        durations["tests_skipped"] = int(skipped.group(1))
    elif ran:
        durations["tests_skipped"] = 0
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            durations,
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    if args.results:
        results = ROOT / args.results
        results.parent.mkdir(parents=True, exist_ok=True)
        results.write_text(
            json.dumps({"tests": _parse_verbose(proc.stdout + proc.stderr)}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(f"TEST_DURATION seconds={elapsed} status={'pass' if code == 0 else 'fail'} output={output}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
