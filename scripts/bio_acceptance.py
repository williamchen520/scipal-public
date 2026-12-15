#!/usr/bin/env python3
"""B9 acceptance runner: deterministic scenarios plus key test modules."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.harness.bio_acceptance import pre_research_gate, run_scenarios

TEST_MODULES = [
    "tests.test_execution_sites",
    "tests.test_site_runner",
    "tests.test_site_jobs",
    "tests.test_code_source_ingest",
    "tests.test_code_workspaces",
    "tests.test_tool_releases",
    "tests.test_bio_cases",
    "tests.test_bio_evidence",
    "tests.test_harness_bio_assertions",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="")
    parser.add_argument("--skip-tests", action="store_true")
    args = parser.parse_args()
    scenarios = run_scenarios()
    gate = pre_research_gate(ROOT / "docs" / "plans" / "bio-agent" / "00-execution-plan.json")
    report = {"ok": bool(scenarios["ok"] and gate["ok"]), "scenarios": scenarios, "b4_gate": gate}
    if not args.skip_tests:
        result = subprocess.run(
            [sys.executable, "-m", "unittest", *TEST_MODULES], cwd=str(ROOT),
            text=True, capture_output=True,
        )
        report["tests"] = {"ok": result.returncode == 0, "command": TEST_MODULES,
                           "tail": (result.stdout + result.stderr)[-4000:]}
        report["ok"] = bool(report["ok"] and result.returncode == 0)
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
