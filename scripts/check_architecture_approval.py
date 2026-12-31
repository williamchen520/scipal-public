#!/usr/bin/env python3
"""Gate ARCHITECTURE.json changes on an explicit human approval marker.

Every commit in the range that touches ARCHITECTURE.json must carry
``[APPROVED_BY_HUMAN]`` in its commit message.  Environment variables are not
consulted, so a CI job or local agent cannot self-approve.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = "[APPROVED_BY_HUMAN]"
TARGET = "ARCHITECTURE.json"


class ApprovalCheckError(RuntimeError):
    pass


def architecture_commits(base: str, head: str) -> list[tuple[str, str]]:
    output = subprocess.check_output(
        [
            "git", "log", "--format=%H%x1f%B%x1e", f"{base}..{head}", "--", TARGET,
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    )
    commits = []
    for record in output.split("\x1e"):
        record = record.strip("\n")
        if not record.strip():
            continue
        sha, _, body = record.partition("\x1f")
        commits.append((sha.strip(), body))
    return commits


def missing_approvals(base: str, head: str) -> list[str]:
    return [
        sha for sha, body in architecture_commits(base, head)
        if MARKER not in body
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args(argv)
    try:
        missing = missing_approvals(args.base, args.head)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"ARCH_APPROVAL_CHECK_ERROR {exc}", file=sys.stderr)
        return 2
    if missing:
        for sha in missing:
            print(
                f"ARCH_APPROVAL_MISSING {sha} touches {TARGET} without {MARKER}",
                file=sys.stderr,
            )
        return 2
    print("ARCH_APPROVAL_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
