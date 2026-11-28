#!/usr/bin/env python3
"""Warn when a change touches codegraph inputs.

Advisory only: never blocks a commit or merge. The hard stale check remains
`python scripts/export_code_graph.py --check` in CI.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIXES = ("routes/", "services/", "plugins/", "mcp_server/", "code_rag/", "build_db/")
EXPLICIT = {"services/observability/tracing.py", "scripts/export_code_graph.py"}


def needs_rebuild(paths: list[str]) -> list[str]:
    hits = []
    for path in paths:
        normalized = path.replace("\\", "/").lstrip("./")
        if normalized in EXPLICIT or normalized.startswith(PREFIXES):
            hits.append(normalized)
    return sorted(set(hits))


def changed(staged: bool, range_spec: str) -> list[str]:
    if staged:
        cmd = ["git", "-C", str(ROOT), "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
    else:
        cmd = ["git", "-C", str(ROOT), "diff", "--name-only", "--diff-filter=ACMR", range_spec]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--staged", action="store_true")
    group.add_argument("--range", dest="range_spec")
    args = parser.parse_args()
    paths = changed(args.staged, args.range_spec or "")
    hits = needs_rebuild(paths)
    if not hits:
        return 0
    print("", file=sys.stderr)
    print("CODEGRAPH_REBUILD_REQUIRED", file=sys.stderr)
    print("  core module or tracing path changed:", file=sys.stderr)
    for path in hits[:12]:
        print(f"    - {path}", file=sys.stderr)
    if len(hits) > 12:
        print(f"    ... {len(hits) - 12} more", file=sys.stderr)
    print("  run: python scripts/export_code_graph.py --write", file=sys.stderr)
    print("  check: python scripts/export_code_graph.py --check", file=sys.stderr)
    print("", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
