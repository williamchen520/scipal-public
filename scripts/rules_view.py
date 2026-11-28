#!/usr/bin/env python3
"""Enumerate all active guard and executable-contract rules."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    guard = load(ROOT / "ARCH_CONTRACT.json")
    spec = load(ROOT / "contract" / "spec.json")
    guard_exceptions = guard.get("exceptions") or []
    spec_exceptions = load(ROOT / "contract" / "exceptions.json").get("exceptions") or []

    rows = []
    for rule in guard.get("rules", []):
        rows.append(
            {
                "source": "ARCH_CONTRACT.json",
                "id": rule.get("id"),
                "kind": rule.get("kind"),
                "severity": rule.get("severity"),
                "checker": "scripts/guard.py",
                "exceptions": len([e for e in guard_exceptions if e.get("rule") == rule.get("id")]),
            }
        )
    for rule in spec.get("rules", []):
        rows.append(
            {
                "source": "contract/spec.json",
                "id": rule.get("id"),
                "kind": rule.get("kind"),
                "severity": rule.get("severity"),
                "checker": rule.get("check"),
                "exceptions": len([e for e in spec_exceptions if e.get("rule") == rule.get("id")]),
            }
        )

    print(f"{'source':24} {'id':28} {'kind':22} {'severity':10} {'exceptions':3} checker")
    for row in rows:
        print(
            f"{row['source']:24} {str(row['id']):28} {str(row['kind']):22} "
            f"{str(row['severity']):10} {row['exceptions']:3d} {row['checker']}"
        )
    print(f"rules total: {len(rows)} (guard={len(guard.get('rules', []))}, spec={len(spec.get('rules', []))})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
