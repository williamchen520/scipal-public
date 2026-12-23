#!/usr/bin/env python3
"""Single-command SciPal hero-case demo.

Default mode replays recorded code/data evidence and runs the local hidden
parameter extraction. Use --live to rerun the code-workbench Docker sandbox
case as well.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_demo(*, live: bool = False, image: str = "scipal-app:latest") -> dict[str, Any]:
    from scripts.run_code_workbench_hero_case import run_case as run_hero_case
    from scripts.run_code_workbench_parameter_case import run_case as run_parameter_case

    hero_case = _load(ROOT / "eval" / "hero" / "code_workbench_hero.json")
    if live:
        hero = run_hero_case(hero_case, image=image)
    else:
        hero = _load(ROOT / "eval" / "results" / "code_workbench_hero.json")

    parameter_case = _load(ROOT / "eval" / "hero" / "code_workbench_parameter_case.json")
    parameter = run_parameter_case(parameter_case)
    scanpy = _load(ROOT / "eval" / "results" / "scanpy_pbmc3k_case.json")

    hero_results = hero.get("results") or {}
    checks = {
        "code_bad_failed": (hero_results.get("bad_proposal") or {}).get("status") == "failed",
        "code_good_passed": (hero_results.get("good_proposal") or {}).get("status") == "passed",
        "parameter_matches": bool(parameter.get("matches"))
        and all(parameter["matches"].values()),
        "scanpy_completed": scanpy.get("status") == "completed",
        "scanpy_shape": (scanpy.get("final_shape") or {}).get("n_obs") == 2638
        and (scanpy.get("final_shape") or {}).get("n_vars") == 1838,
        "scanpy_artifacts": scanpy.get("artifact_count") == 9,
    }
    return {
        "ok": all(checks.values()),
        "mode": "live" if live else "recorded",
        "checks": checks,
        "story": [
            "Does the code work? -> sandbox test catches a hidden regression.",
            "Is the process trustworthy? -> PBMC3K workflow with human gates and 9 artifacts.",
            "Are critical parameters visible? -> hidden THRESHOLD is critical + hidden.",
        ],
        "code_workbench": {
            "case_id": hero.get("case_id"),
            "bad_proposal": (hero_results.get("bad_proposal") or {}).get("status"),
            "good_proposal": (hero_results.get("good_proposal") or {}).get("status"),
        },
        "hidden_parameter": {
            "case_id": parameter.get("case_id"),
            "hidden_critical": (parameter.get("actual") or {}).get("hidden_critical") or [],
            "matches": parameter.get("matches"),
        },
        "scanpy_pbmc3k": {
            "case_id": scanpy.get("case_id"),
            "status": scanpy.get("status"),
            "final_shape": scanpy.get("final_shape"),
            "artifact_count": scanpy.get("artifact_count"),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="rerun the Docker sandbox case")
    parser.add_argument("--image", default="scipal-app:latest")
    parser.add_argument(
        "--output",
        default=str(ROOT / "eval" / "results" / "hero_case_demo.json"),
    )
    args = parser.parse_args(argv)
    report = run_demo(live=args.live, image=args.image)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
