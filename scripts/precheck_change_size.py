#!/usr/bin/env python3
"""PRE-002 change-size gate.

Counts effective added/modified lines from a git diff:
  - additions only (a modified line appears as an addition)
  - blank lines excluded
  - single-line comments excluded

Thresholds:
  >= 300  yellow warning, pass
  >= 500  red block; requires [BULK_CHANGE_APPROVED] + human review
  stock module with test contract and >= 200 lines in one file: HIGH warning
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
BULK_SENTINEL = ROOT / ".git" / "SCIPAL_BULK_CHANGE_APPROVED"
BULK_NOTE = re.compile(r"^docs/(?:bulk-change|复核)-.*\.md$")
WARN_LINES = 300
BLOCK_LINES = 500
STOCK_HIGH_LINES = 200
COMMENT_PREFIXES = ("#", "//", "--", "/*", "<!--")
CODE_SUFFIXES = {".py", ".js", ".ts", ".tsx", ".jsx", ".sql", ".sh", ".ps1", ".html", ".css"}


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def effective_line(line: str) -> bool:
    text = line.rstrip("\n")
    stripped = text.strip()
    if not stripped:
        return False
    return not any(stripped.startswith(prefix) for prefix in COMMENT_PREFIXES)


def count_added(text: str) -> int:
    total = 0
    for line in text.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        if effective_line(line[1:]):
            total += 1
    return total


def diff_files(base: str | None) -> list[str]:
    args = ["diff", "--name-only"]
    if base:
        args.append(f"{base}...HEAD")
    else:
        args.append("--cached")
    return [
        line.strip()
        for line in git(*args).stdout.splitlines()
        if line.strip() and Path(line.strip()).suffix in CODE_SUFFIXES
    ]


def file_added(rel: str, base: str | None) -> int:
    args = ["diff", "--unified=0", "--no-color"]
    if base:
        args.append(f"{base}...HEAD")
    else:
        args.append("--cached")
    args += ["--", rel]
    return count_added(git(*args).stdout)


def stock_test_contract(rel: str, base: str | None = None) -> list[str]:
    path = ROOT / rel
    if path.suffix != ".py" or not path.exists():
        return []
    from scripts.precheck_stock_module import added_in_base, is_added, module_name, test_imports, tracked_in_head

    if is_added(path) or added_in_base(path, base) or not tracked_in_head(path):
        return []
    mod = module_name(path)
    return test_imports(mod) if mod else []


def staged_bulk_note() -> str:
    staged = [line.strip() for line in git("diff", "--cached", "--name-only").stdout.splitlines() if line.strip()]
    for rel in staged:
        if BULK_NOTE.match(rel):
            text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
            if "[BULK_CHANGE_APPROVED]" in text:
                return rel
    return ""


def approved(mode: str) -> tuple[bool, str]:
    if os.environ.get("SCIPAL_BULK_CHANGE_APPROVED") != "1":
        return False, ""
    if mode == "base":
        return True, "CI label"
    note = staged_bulk_note()
    return (True, note) if note else (False, "")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--staged", action="store_true", help="check staged changes (default)")
    parser.add_argument("--base", default="", help="check base...HEAD diff (CI)")
    args = parser.parse_args()
    mode = "base" if args.base else "staged"
    files = diff_files(args.base or None)
    rows = []
    total = 0
    for rel in files:
        added = file_added(rel, args.base or None)
        if added == 0:
            continue
        total += added
        high = added >= STOCK_HIGH_LINES and bool(stock_test_contract(rel, args.base or None))
        rows.append({"path": rel, "added": added, "high": high})
    rows.sort(key=lambda row: row["added"], reverse=True)

    level = "NORMAL"
    if total >= BLOCK_LINES:
        level = "BLOCK"
    elif total >= WARN_LINES:
        level = "WARN"

    print("===== PRE-002 change size =====")
    print(f"total_effective={total}")
    print(f"level={level}")
    print(f"thresholds: warn={WARN_LINES} block={BLOCK_LINES} stock_high={STOCK_HIGH_LINES}")
    for row in rows[:20]:
        marker = " HIGH" if row["high"] else ""
        print(f"{row['path']} | effective={row['added']}{marker}")

    if level == "WARN":
        print("YELLOW_WARNING: >=300 effective lines; human review recommended; commit not blocked")
    if level == "BLOCK":
        ok, source = approved(mode)
        if not ok:
            print("RED_BLOCK: >=500 effective lines; DSH must not commit/merge without approval")
            print("stage docs/bulk-change-<topic>.md with [BULK_CHANGE_APPROVED],")
            print("human reviews contract/stock/tests, then set SCIPAL_BULK_CHANGE_APPROVED=1")
            return 1
        if mode != "base":
            BULK_SENTINEL.write_text("1\n", encoding="utf-8")
        print(f"BULK_CHANGE_APPROVED accepted via {source}; commit message must contain [BULK_CHANGE_APPROVED]")
    if any(row["high"] for row in rows):
        print("HIGH_RISK: stock module with test contract has >=200 effective lines in one file")
    print("PRE_002_OK")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"GATE_INTERNAL_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
