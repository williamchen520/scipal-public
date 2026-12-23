#!/usr/bin/env python3
"""Run the hidden-critical-parameter Code Workbench case."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def run_case(case: dict[str, Any]) -> dict[str, Any]:
    from services.runtime.code_parameters import extract_from_files

    extraction = extract_from_files(case.get("files") or []).to_dict()
    expected = case.get("expected") or {}
    actual = {
        "critical_parameters": sorted(extraction.get("critical_parameters") or []),
        "hidden_critical": sorted(extraction.get("hidden_critical") or []),
        "parameters": {
            f"{item.get('source')}:{item['name']}": {
                "critical": bool(item.get("critical")),
                "hidden": bool(item.get("hidden")),
                "default": item.get("default"),
            }
            for item in extraction.get("parameters") or []
        },
    }
    expected_params = {
        key: {
            "critical": bool(value.get("critical")),
            "hidden": bool(value.get("hidden")),
            "default": value.get("default"),
        }
        for key, value in (expected.get("parameters") or {}).items()
    }
    return {
        "case_id": case.get("id"),
        "title": case.get("title"),
        "expected": {
            "critical_parameters": sorted(expected.get("critical_parameters") or []),
            "hidden_critical": sorted(expected.get("hidden_critical") or []),
        },
        "actual": actual,
        "matches": {
            "critical_parameters": actual["critical_parameters"]
            == sorted(expected.get("critical_parameters") or []),
            "hidden_critical": actual["hidden_critical"]
            == sorted(expected.get("hidden_critical") or []),
            "parameters": actual["parameters"] == expected_params,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--case",
        default=str(ROOT / "eval" / "hero" / "code_workbench_parameter_case.json"),
    )
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "code_workbench_parameter_case.json"),
    )
    args = parser.parse_args(argv)
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    report = run_case(case)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
