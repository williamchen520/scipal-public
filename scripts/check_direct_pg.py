#!/usr/bin/env python3
"""Fail when new direct psycopg.connect calls bypass the shared pool.

The allowlist is explicit debt from the W4 H3 baseline. Convert a file, lower
its count, then remove the entry; new files or increased counts fail CI.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ("services", "routes")
PATTERN = re.compile(r"psycopg\.connect\(")

ALLOWLIST = {
    "services/artifacts/store.py": 5,
    "services/db/pg_pool.py": 1,
    "services/evidence/anchors.py": 1,
    "services/evidence/reanchor.py": 3,
    "services/hypothesis/candidates.py": 1,
    "services/imports/code_build.py": 1,
    "services/imports/paper_build.py": 1,
    "services/observability/trace_query.py": 1,
    "services/observability/trace_store.py": 1,
    "services/online/abstract_paper.py": 1,
    "services/online/ingest.py": 2,
    "services/papers/annotations.py": 4,
    "services/papers/bindings.py": 1,
    "services/papers/citations.py": 6,
    "services/papers/enrich.py": 1,
    "services/papers/external_ids.py": 3,
    "services/papers/modules.py": 1,
    "services/papers/reference_backfill.py": 2,
    "services/papers/review.py": 5,
    "services/papers/sentences.py": 1,
    "services/rag_control/registry.py": 1,
    "services/scheduler/worker.py": 1,
}


def scan(root: Path = ROOT) -> dict[str, int]:
    found: dict[str, int] = {}
    for name in DIRS:
        base = root / name
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            count = len(PATTERN.findall(path.read_text(encoding="utf-8", errors="replace")))
            if count:
                found[path.relative_to(root).as_posix()] = count
    return found


def violations(found: dict[str, int], allow: dict[str, int] | None = None) -> list[str]:
    allow = ALLOWLIST if allow is None else allow
    issues = []
    for path, count in sorted(found.items()):
        allowed = allow.get(path)
        if allowed is None:
            issues.append(f"unregistered direct psycopg.connect: {path} ({count})")
        elif count > allowed:
            issues.append(f"direct psycopg.connect count grew: {path} ({allowed} -> {count})")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    found = scan()
    issues = violations(found)
    if args.json:
        print(json.dumps({"found": found, "issues": issues, "ok": not issues}, indent=2))
    else:
        print(f"direct_pg_files={len(found)} direct_pg_calls={sum(found.values())}")
        for issue in issues:
            print(f"ERROR {issue}")
        print("OK" if not issues else "FAILED")
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
