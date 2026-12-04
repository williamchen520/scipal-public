"""S-01 rule ledger: validate and record real save dates."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = Path("docs/architecture/rule-ledger.json")
REQUIRED = ("rule_id", "origin", "scope", "last_saved", "never_retire")
NEVER_RETIRE = {"sdd.pipeline-falsify", "rule.0.arch-readonly", "rule.0a.arch-review", "rule.2.human-approval", "rule.3.research-separation", "rule.11.merge-order", "rule.12.no-red-merge"}


def load(root: Path = ROOT) -> dict:
    return json.loads((root / LEDGER).read_text(encoding="utf-8"))


def validate(data: dict) -> list[str]:
    errors = []
    rules = data.get("rules") or []
    ids = [rule.get("rule_id") for rule in rules]
    if len(ids) != len(set(ids)):
        errors.append("duplicate rule_id")
    for rule in rules:
        for key in REQUIRED:
            if key not in rule:
                errors.append(f"{rule.get('rule_id', '?')}: missing {key}")
        if rule.get("rule_id") in NEVER_RETIRE and not rule.get("never_retire"):
            errors.append(f"{rule.get('rule_id')}: must never_retire")
    return errors


def touch(data: dict, rule_id: str, date: str, reason: str = "") -> None:
    for rule in data.get("rules", []):
        if rule.get("rule_id") == rule_id:
            rule["last_saved"] = date
            if reason:
                rule["last_saved_reason"] = reason
            return
    raise KeyError(rule_id)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--touch", default="")
    parser.add_argument("--reason", default="")
    parser.add_argument("--date", default=dt.date.today().isoformat())
    args = parser.parse_args()
    path = ROOT / LEDGER
    data = load(ROOT)
    if args.touch:
        try:
            touch(data, args.touch, args.date, args.reason)
        except KeyError:
            print(f"unknown rule: {args.touch}", file=sys.stderr)
            return 1
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"touched {args.touch} {args.date}")
        return 0
    errors = validate(data)
    for error in errors:
        print(error)
    print(f"rules: {len(data.get('rules', []))} errors={len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
