"""A: evaluate impact_analysis output against thresholds.

Only contract surfaces block; wide module/route counts warn. The label is a
human action, checked by the workflow, never added by this script.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_THRESHOLDS = Path("docs/architecture/impact-thresholds.json")


def evaluate(impact: dict, thresholds: dict, reviewed: bool) -> tuple[list[str], list[str]]:
    warnings: list[str] = []
    errors: list[str] = []
    counts = impact.get("counts") or {}
    if int(counts.get("modules") or 0) > int(thresholds.get("wide_modules") or 10**9):
        warnings.append(f"impact:wide modules={counts.get('modules')}")
    if int(counts.get("routes") or 0) > int(thresholds.get("wide_routes") or 10**9):
        warnings.append(f"impact:wide routes={counts.get('routes')}")
    blocked = set(thresholds.get("contract_surfaces_block") or [])
    hit = blocked & set(impact.get("contract_surfaces") or [])
    if hit and not reviewed:
        errors.append(
            f"contract surfaces {sorted(hit)} require label "
            f"{thresholds.get('require_label') or 'impact-reviewed'}"
        )
    return warnings, errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--thresholds", default=str(ROOT / DEFAULT_THRESHOLDS))
    parser.add_argument("--reviewed", action="store_true")
    args = parser.parse_args()
    impact = json.loads(Path(args.input).read_text(encoding="utf-8"))
    thresholds = json.loads(Path(args.thresholds).read_text(encoding="utf-8"))
    reviewed = args.reviewed or os.environ.get("IMPACT_REVIEWED", "") == "1"
    warnings, errors = evaluate(impact, thresholds, reviewed)
    for warning in warnings:
        print(f"WARN {warning}")
    for error in errors:
        print(f"ERROR {error}")
    print(
        f"impact: changed={impact.get('counts', {}).get('changed')} "
        f"modules={impact.get('counts', {}).get('modules')} "
        f"routes={impact.get('counts', {}).get('routes')} "
        f"warnings={len(warnings)} errors={len(errors)}"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
