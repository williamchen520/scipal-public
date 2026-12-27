#!/usr/bin/env python3
"""Refresh all generated architecture/API artifacts in one command."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMANDS = (
    ("generate_all", ["scripts/generate_all.py"]),
    ("code_graph", ["scripts/export_code_graph.py"]),
    ("codemap", ["scripts/export_codemap.py"]),
    ("openapi", ["scripts/export_openapi.py"]),
)
RELEVANT_PREFIXES = ("services/", "routes/", "plugins/", "scripts/", "contract/")
RELEVANT_FILES = {"ARCHITECTURE.json", "api_server.py", "api_server_factory.py"}


def refresh(*, check: bool = False) -> int:
    failures: list[str] = []
    for name, command in COMMANDS:
        mode = "--check" if check else "--write"
        print(f"== {name} ==", flush=True)
        proc = subprocess.run([sys.executable, *command, mode], cwd=ROOT)
        if proc.returncode != 0:
            failures.append(name)
    if failures:
        print("REFRESH_FAILED " + ",".join(failures), file=sys.stderr)
        return 1
    print("REFRESH_OK")
    return 0


def _staged_files() -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
        cwd=ROOT, text=True, capture_output=True,
    )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()] if proc.returncode == 0 else []


def _has_unstaged_tracked_changes() -> bool:
    return subprocess.run(["git", "diff", "--quiet"], cwd=ROOT).returncode != 0


def auto_staged() -> int:
    """Refresh only for relevant staged changes and a clean worktree."""
    relevant = [
        path for path in _staged_files()
        if path in RELEVANT_FILES or path.startswith(RELEVANT_PREFIXES)
    ]
    if not relevant:
        return 0
    if _has_unstaged_tracked_changes():
        print(
            "AUTO_REFRESH_SKIPPED unstaged tracked changes present; "
            "run python scripts/dev.py refresh",
            file=sys.stderr,
        )
        return 0
    if refresh():
        return 1
    staged = subprocess.run(["git", "add", "-u"], cwd=ROOT)
    if staged.returncode == 0:
        print("AUTO_REFRESH_STAGED")
    return staged.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--auto-staged", action="store_true",
        help="refresh and stage generated artifacts for relevant clean staged changes",
    )
    args = parser.parse_args(argv)
    if args.auto_staged:
        return auto_staged()
    return refresh(check=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
