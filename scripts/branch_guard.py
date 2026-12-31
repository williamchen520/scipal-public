#!/usr/bin/env python3
"""Refuse commits on protected branches.

The repository workflow is: task branch -> local tests/CI -> PR -> human merge
into dev.  A commit made directly on dev bypasses review and the local merge
gate, so the pre-commit hook runs this guard first.

Usage:
    python scripts/branch_guard.py
    python scripts/branch_guard.py --branch dev

Exit codes:
    0  allowed (task branch, detached HEAD, or explicit override)
    1  blocked (protected branch; SCIPAL_ALLOW_PROTECTED_COMMIT=1 overrides)
    2  git invocation failed
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTECTED_BRANCHES = frozenset({"dev", "master", "main"})
OVERRIDE_ENV = "SCIPAL_ALLOW_PROTECTED_COMMIT"


def _git(args: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
    )


def current_branch(cwd: Path = ROOT) -> str:
    """Return the checked-out branch, or "" for a detached HEAD."""
    proc = _git(["symbolic-ref", "--quiet", "--short", "HEAD"], cwd)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def evaluate(branch: str, *, override: bool = False) -> tuple[bool, str]:
    """Decide whether a commit on ``branch`` is allowed."""
    label = branch or "(detached)"
    if branch not in PROTECTED_BRANCHES:
        return True, f"BRANCH_GUARD_OK branch={label}"
    if override:
        return True, f"BRANCH_GUARD_OVERRIDDEN branch={branch} ({OVERRIDE_ENV}=1)"
    return False, (
        f"BRANCH_GUARD_BLOCKED branch={branch}: protected branches only move via "
        "PR merge; create a task branch (git switch -c task/<name>). "
        "See docs/Git-分支保护与钩子.md section 7 for recovery."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--branch",
        default=None,
        help="branch to check (default: current HEAD branch)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="kept for hook readability; checks the current branch",
    )
    args = parser.parse_args(argv)
    branch = args.branch if args.branch is not None else current_branch()
    if branch is None:
        print("BRANCH_GUARD_FAILED git symbolic-ref failed", file=sys.stderr)
        return 2
    override = os.environ.get(OVERRIDE_ENV) == "1"
    allowed, message = evaluate(branch, override=override)
    stream = sys.stdout if allowed else sys.stderr
    print(message, file=stream)
    return 0 if allowed else 1


if __name__ == "__main__":
    raise SystemExit(main())
