#!/usr/bin/env python3
"""One-command release preflight for SciPal.

Runs the full local gate, the Vue test/build checks and the source-snapshot
dry run. This script does not create a release, restore a database, or start
services; it only verifies that the repository is ready for those steps.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _npm() -> str | None:
    if os.name == "nt":
        return shutil.which("npm.cmd") or shutil.which("npm")
    return shutil.which("npm")


def _clean_tracked_tree() -> bool:
    result = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0 and not result.stdout.strip()


def _step(label: str, command: list[str], *, cwd: Path = ROOT) -> dict[str, object]:
    print(f"== {label} ==")
    result = subprocess.run([str(item) for item in command], cwd=cwd)
    return {"label": label, "ok": result.returncode == 0, "returncode": result.returncode}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-gate", action="store_true", help="skip scripts/local_merge_gate.py")
    parser.add_argument("--skip-web", action="store_true", help="skip Vue tests and build")
    parser.add_argument("--skip-snapshot", action="store_true", help="skip source snapshot dry-run")
    parser.add_argument("--allow-dirty", action="store_true", help="allow tracked working-tree changes")
    parser.add_argument("--report", default="", help="optional JSON report path")
    args = parser.parse_args(argv)

    steps: list[dict[str, object]] = []
    if not args.allow_dirty and not _clean_tracked_tree():
        print("RELEASE_PREFLIGHT_FAILED tracked working tree is dirty", file=sys.stderr)
        return 1
    if not args.skip_gate:
        steps.append(_step("local merge gate", [sys.executable, "scripts/local_merge_gate.py"]))
        if not steps[-1]["ok"]:
            return _finish(steps, args.report)
    if not args.skip_web:
        npm = _npm()
        if not npm:
            print("RELEASE_PREFLIGHT_FAILED npm was not found", file=sys.stderr)
            return _finish(steps, args.report)
        web = ROOT / "web"
        steps.append(_step("web tests", [npm, "test"], cwd=web))
        if steps[-1]["ok"]:
            steps.append(_step("web build", [npm, "run", "build"], cwd=web))
        if not steps[-1]["ok"]:
            return _finish(steps, args.report)
    if not args.skip_snapshot:
        steps.append(
            _step(
                "source snapshot dry-run",
                [sys.executable, "scripts/build_project_release.py", "--dry-run"],
            )
        )
    return _finish(steps, args.report)


def _finish(steps: list[dict[str, object]], report_path: str) -> int:
    ok = all(bool(step["ok"]) for step in steps)
    for step in steps:
        print(f"{'OK' if step['ok'] else 'FAILED'} {step['label']}")
    if report_path:
        path = Path(report_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"ok": ok, "steps": steps}, indent=2) + "\n", encoding="utf-8")
    print("RELEASE_PREFLIGHT_OK" if ok else "RELEASE_PREFLIGHT_FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
