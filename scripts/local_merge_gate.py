#!/usr/bin/env python3
"""Run and verify the authoritative local pre-merge gate.

The gate runs the complete local CI (including the full unit test suite) and
records a commit-bound report. GitHub Actions is advisory when unavailable;
this report is the local fallback evidence.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.test_resources import ExclusiveLock, ResourceError


def _git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8"
    ).strip()


def _clean_tracked() -> bool:
    return not _git("status", "--porcelain", "--untracked-files=no")


def verify_report(
    report: dict[str, Any],
    *,
    commit: str,
    tree: str,
    clean: bool,
) -> list[str]:
    errors: list[str] = []
    if report.get("status") != "passed":
        errors.append("gate report status is not passed")
    if str(report.get("commit") or "") != commit:
        errors.append("gate report commit does not match HEAD")
    if str(report.get("tree") or "") != tree:
        errors.append("gate report tree does not match HEAD")
    if not clean:
        errors.append("tracked working tree is dirty")
    if not report.get("tests_run"):
        errors.append("gate report has no full test count")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--base", default="dev")
    parser.add_argument(
        "--report",
        default=str(ROOT / "artifacts" / "local-merge-gate.json"),
    )
    args = parser.parse_args(argv)
    commit = _git("rev-parse", "HEAD")
    tree = _git("rev-parse", "HEAD^{tree}")
    clean = _clean_tracked()
    report_path = Path(args.report)
    if args.verify_only:
        if not report_path.is_file():
            print("LOCAL_MERGE_GATE_FAILED missing report", file=sys.stderr)
            return 1
        report = json.loads(report_path.read_text(encoding="utf-8"))
        errors = verify_report(report, commit=commit, tree=tree, clean=clean)
        if errors:
            for error in errors:
                print(f"LOCAL_MERGE_GATE_FAILED {error}", file=sys.stderr)
            return 1
        print(f"LOCAL_MERGE_GATE_OK commit={commit[:12]} tests={report.get('tests_run')}")
        return 0
    if not clean:
        print("LOCAL_MERGE_GATE_FAILED tracked working tree is dirty", file=sys.stderr)
        return 1
    lock = ExclusiveLock(ROOT / "artifacts" / "full-gate.lock")
    try:
        lock.acquire()
    except ResourceError as exc:
        print(f"LOCAL_MERGE_GATE_FAILED {exc}", file=sys.stderr)
        return 1
    try:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "local_ci.py")],
            cwd=ROOT,
        )
        summary_path = ROOT / "artifacts" / "local-ci-tests.json"
        summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {}
        tests_run = int(summary.get("tests_run") or 0)
        status = "passed" if proc.returncode == 0 and tests_run > 0 else "failed"
        report = {
            "schema": "scipal.local_merge_gate.v1",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "commit": commit,
            "tree": tree,
            "base": args.base,
            "status": status,
            "local_ci_exit_code": proc.returncode,
            "tests_run": tests_run,
            "tests_skipped": int(summary.get("tests_skipped") or 0),
            "remote_actions_required": False,
            "note": "Full local CI includes tests and static gates; GitHub Actions may be unavailable.",
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if status != "passed":
            print("LOCAL_MERGE_GATE_FAILED", file=sys.stderr)
            return 1
        print(f"LOCAL_MERGE_GATE_OK commit={commit[:12]} tests={tests_run}")
        return 0
    finally:
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main())
