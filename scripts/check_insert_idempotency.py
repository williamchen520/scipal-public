"""H4: freeze non-idempotent production INSERTs and fail on new ones.

The baseline stores the current count per file/table. New INSERTs without
`ON CONFLICT` must either add a conflict target or extend the baseline with
an explicit reason in review.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "docs/architecture/insert-idempotency-baseline.json"
EXEMPTIONS = ROOT / "docs/architecture/insert-idempotency-exemptions.json"
INSERT = re.compile(r"INSERT\s+INTO\s+([A-Za-z_][\w.]*)", re.IGNORECASE)
ON_CONFLICT = re.compile(r"ON\s+CONFLICT", re.IGNORECASE)
ROOTS = ("services", "routes", "deploy/sql", "code_rag")


def scan() -> Counter[tuple[str, str]]:
    counts: Counter[tuple[str, str]] = Counter()
    for root_name in ROOTS:
        for path in (ROOT / root_name).rglob("*"):
            if path.suffix.lower() not in {".py", ".sql"} or not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for match in INSERT.finditer(text):
                tail = text[match.start() : match.start() + 2500]
                if ON_CONFLICT.search(tail):
                    continue
                rel = path.relative_to(ROOT).as_posix()
                counts[(rel, match.group(1).lower())] += 1
    return counts


def load_baseline() -> dict[str, dict[str, int]]:
    if not BASELINE.exists():
        return {}
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    return data.get("counts", {})


def summary() -> dict[str, int]:
    baseline = load_baseline()
    total = sum(sum(tables.values()) for tables in baseline.values())
    exempt = 0
    if EXEMPTIONS.exists():
        data = json.loads(EXEMPTIONS.read_text(encoding="utf-8"))
        exempt = sum(int(item.get("count", 0)) for item in data.get("items", {}).values())
    return {"debt": total, "exempt": exempt, "actionable": max(0, total - exempt)}


def check() -> list[str]:
    baseline = load_baseline()
    errors: list[str] = []
    for (file, table), count in sorted(scan().items()):
        allowed = max(
            int(baseline.get(file, {}).get(table, 0)),
            int(baseline.get(file, {}).get(table.rsplit(".", 1)[-1], 0)),
        )
        if count > allowed:
            errors.append(f"{file}: {table} {count} > baseline {allowed}")
    return errors


def write_baseline() -> int:
    counts: dict[str, dict[str, int]] = {}
    for (file, table), count in sorted(scan().items()):
        counts.setdefault(file, {})[table] = count
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    BASELINE.write_text(
        json.dumps(
            {
                "note": "H4 baseline; burn down, never grow silently.",
                "counts": counts,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return sum(sum(t.values()) for t in counts.values())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.write:
        print(f"wrote baseline entries={write_baseline()}")
        return 0
    errors = check()
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors, **summary()}, ensure_ascii=False, indent=2))
    else:
        for error in errors:
            print(error)
        print(f"insert-idempotency: {'OK' if not errors else str(len(errors)) + ' new non-idempotent INSERT(s)'}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
