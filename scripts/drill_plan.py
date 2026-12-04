"""C-05 mutation drill plan validator.

Validates the quarterly drill plan; it never injects mutations.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = Path("docs/incidents/mutation-drill.json")
LAYERS = {"rule", "contract", "replay", "invariant", "test", "manual"}
REQUIRED = ("id", "mutation", "target", "expected_layers", "abort_if")


def validate(plan: dict) -> list[str]:
    errors: list[str] = []
    if plan.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    scenarios = plan.get("scenarios")
    if not isinstance(scenarios, list) or len(scenarios) < 4:
        return errors + ["scenarios must contain at least 4 entries"]
    seen: set[str] = set()
    for scenario in scenarios:
        for key in REQUIRED:
            if key not in scenario:
                errors.append(f"{scenario.get('id', '?')}: missing {key}")
        scenario_id = str(scenario.get("id") or "")
        if scenario_id in seen:
            errors.append(f"duplicate id: {scenario_id}")
        seen.add(scenario_id)
        layers = scenario.get("expected_layers") or []
        if not layers:
            errors.append(f"{scenario_id}: expected_layers is empty")
        for layer in layers:
            if layer not in LAYERS:
                errors.append(f"{scenario_id}: unknown layer {layer}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    plan = json.loads((ROOT / PLAN).read_text(encoding="utf-8"))
    errors = validate(plan)
    if args.check:
        for error in errors:
            print(error)
        print(f"scenarios: {len(plan.get('scenarios', []))} errors={len(errors)}")
        return 1 if errors else 0
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
