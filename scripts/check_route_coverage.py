"""DOC-05: route coverage inventory and gate.

Compares ARCHITECTURE.json endpoints with paths mentioned in tests/.
This is a weak but deterministic gate: it catches whole route modules that no
test even mentions, while detailed 401/403/400/200 behavior stays in tests.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCH = ROOT / "ARCHITECTURE.json"
TESTS = ROOT / "tests"
PARAM = re.compile(r"<[^>]+>")


def _test_text() -> str:
    return "\n".join(
        path.read_text(encoding="utf-8", errors="ignore")
        for path in TESTS.rglob("test_*.py")
    )


def coverage() -> tuple[list[str], list[str]]:
    data = json.loads(ARCH.read_text(encoding="utf-8"))
    rules = sorted({
        str(item.get("rule") or "")
        for item in data.get("api", {}).get("endpoints", [])
        if item.get("rule")
    })
    text = _test_text()
    covered = []
    missing = []
    for rule in rules:
        # Match the literal path before parameters, e.g. /api/papers/<id>/trace
        prefix = PARAM.split(rule)[0].rstrip("/")
        needle = prefix or rule
        (covered if needle in text else missing).append(rule)
    return covered, missing


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min", type=float, default=0.30)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    covered, missing = coverage()
    total = len(covered) + len(missing)
    ratio = len(covered) / total if total else 1.0
    if args.json:
        print(json.dumps({
            "total": total, "covered": len(covered), "ratio": round(ratio, 3),
            "missing": missing,
        }, ensure_ascii=False))
    else:
        print(f"route coverage: {len(covered)}/{total} ({ratio:.1%})")
        for rule in missing[:20]:
            print(f"  missing: {rule}")
    return 0 if ratio >= args.min else 1


if __name__ == "__main__":
    raise SystemExit(main())
