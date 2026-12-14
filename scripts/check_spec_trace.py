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
HITL = ROOT / "contract" / "hitl.spec.json"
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

    hitl = json.loads(HITL.read_text(encoding="utf-8"))
    for invariant in hitl.get("invariants", []):
        invariant_id = invariant.get("id", "")
        if not invariant_id:
            errors.append("HITL invariant with empty id")
            continue
        if f"`{invariant_id}`" not in text:
            errors.append(f"missing acceptance row for `{invariant_id}`")
        test_ref = invariant.get("test", "")
        match = re.match(r"(tests/[^:]+)::([A-Za-z_][A-Za-z0-9_]*)", test_ref)
        if not match:
            errors.append(f"{invariant_id} has no test binding")
            continue
        test_file, test_name = match.groups()
        test_path = ROOT / test_file
        if not test_path.exists():
            errors.append(f"missing test file: {test_file}")
        elif not re.search(rf"^\s*def\s+{re.escape(test_name)}\s*\(", test_path.read_text(encoding="utf-8"), re.MULTILINE):
            errors.append(f"missing test function: {test_file}::{test_name}")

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
    print(f"spec-trace: {len(rules)} rules + {len(hitl.get('invariants', []))} invariants covered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
