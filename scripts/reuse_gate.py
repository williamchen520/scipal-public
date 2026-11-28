#!/usr/bin/env python3
"""Require a reuse-check declaration when a PR adds core modules.

The declaration is intentionally human/agent prose, not semantic analysis:
  - which existing implementations were searched
  - why they cannot be reused

Only PRs that add files under core paths are asked. Tests/scripts are excluded.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_PREFIXES = ("services/", "routes/", "code_rag/", "plugins/adapters/", "plugins/ports/")
EXCLUDE_PREFIXES = ("tests/", "scripts/")
DECLARATION_HEADINGS = ("复用检查", "先找再写")
REASON_MARKERS = ("未复用原因", "为什么不能复用", "不能复用")


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def added_core_files(base: str) -> list[str]:
    args = ["diff", "--name-status", "--no-renames"]
    args.append(f"{base}...HEAD" if base else "--cached")
    result = []
    for line in git(*args).stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2 or parts[0].strip() != "A":
            continue
        rel = parts[1].strip().replace("\\", "/")
        if rel.endswith("/__init__.py") or rel in {"__init__.py", "conftest.py"}:
            continue
        if rel.startswith(EXCLUDE_PREFIXES):
            continue
        if rel.startswith(CORE_PREFIXES):
            result.append(rel)
    return result


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="")
    parser.add_argument("--body-env", default="PR_BODY")
    parser.add_argument("--body-file", type=Path)
    args = parser.parse_args()

    added = added_core_files(args.base)
    if not added:
        print("REUSE_GATE_OK (no new core modules)")
        return 0

    if args.body_file:
        body = args.body_file.read_text(encoding="utf-8", errors="replace")
    else:
        body = os.environ.get(args.body_env, "")

    has_heading = any(marker in body for marker in DECLARATION_HEADINGS)
    has_reason = any(marker in body for marker in REASON_MARKERS)

    print("===== reuse gate =====")
    for rel in added:
        print(f"NEW_CORE_MODULE: {rel}")
    if not (has_heading and has_reason):
        print("BLOCK: new core modules require a reuse declaration in PR body")
        print("Add: ## 复用检查 / 检索了 / 未复用原因")
        return 1
    print("REUSE_GATE_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
