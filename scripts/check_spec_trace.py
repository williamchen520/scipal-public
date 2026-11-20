#!/usr/bin/env python3
"""Check that every executable-contract rule has an acceptance row and a test.

This is a documentation-to-test traceability check. It does not modify
contract/spec.json or its approval hash.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "contract" / "spec.json"
MATRIX = ROOT / "docs" / "sdd" / "ACCEPTANCE-MATRIX.md"
TEST_REF = re.compile(r"`(tests/[^`]+\.py)::([A-Za-z_][A-Za-z0-9_]*)`")


def main() -> int:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    text = MATRIX.read_text(encoding="utf-8")
    rules = [rule.get("id", "") for rule in spec.get("rules", [])]
    errors: list[str] = []

    for rule in rules:
        if not rule:
            errors.append("spec rule with empty id")
            continue
        if f"`{rule}`" not in text:
            errors.append(f"missing acceptance row for `{rule}`")

    for test_file, test_name in sorted(set(TEST_REF.findall(text))):
        path = ROOT / test_file
        if not path.exists():
            errors.append(f"missing test file: {test_file}")
            continue
        if not re.search(rf"^\s*def\s+{re.escape(test_name)}\s*\(", path.read_text(encoding="utf-8"), re.MULTILINE):
            errors.append(f"missing test function: {test_file}::{test_name}")

    if errors:
        for error in errors:
            print(f"spec-trace: {error}", file=sys.stderr)
        return 1
    print(f"spec-trace: {len(rules)} rules covered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
