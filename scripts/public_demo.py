"""P0.4: offline public demo (no private data, no network)."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.plugins import PluginRegistry, PluginRunner  # noqa: E402
from services.runtime.scanpy_workflow import pbmc3k_contract  # noqa: E402
from scripts.run_code_workbench_parameter_case import run_case as run_parameter_case  # noqa: E402

DEMO_CASES = ROOT / "eval" / "plugins" / "demo_cases.json"
PBMC3K_STEP = ROOT / "scripts" / "scanpy_pbmc3k_step.py"
HERO_RESULT = ROOT / "eval" / "results" / "code_workbench_hero.json"
SCANPY_RESULT = ROOT / "eval" / "results" / "scanpy_pbmc3k_case.json"
PARAMETER_CASE = ROOT / "eval" / "hero" / "code_workbench_parameter_case.json"


def run_demo() -> dict[str, Any]:
    cases = json.loads(DEMO_CASES.read_text(encoding="utf-8")).get("cases") or []
    registry = PluginRegistry().load()
    with tempfile.TemporaryDirectory() as tmp:
        runner = PluginRunner(registry, run_log=Path(tmp) / "runs.jsonl")
        runs = [
            runner.run(
                "echo", case["input"], dataset_hash="public-demo",
                task_id=f"demo_{case['case_id']}", correlation_id="public-demo",
            )
            for case in cases
        ]
    contract = pbmc3k_contract()
    nodes = contract.get("nodes") or []
    hero = json.loads(HERO_RESULT.read_text(encoding="utf-8")) if HERO_RESULT.is_file() else {}
    hero_results = hero.get("results") or {}
    hero_ok = (
        (hero_results.get("bad_proposal") or {}).get("status") == "failed"
        and (hero_results.get("good_proposal") or {}).get("status") == "passed"
    )
    parameter = (
        run_parameter_case(json.loads(PARAMETER_CASE.read_text(encoding="utf-8")))
        if PARAMETER_CASE.is_file()
        else {}
    )
    parameter_ok = bool(parameter.get("matches")) and all(parameter["matches"].values())
    scanpy = json.loads(SCANPY_RESULT.read_text(encoding="utf-8")) if SCANPY_RESULT.is_file() else {}
    scanpy_ok = (
        scanpy.get("status") == "completed"
        and (scanpy.get("final_shape") or {}).get("n_obs") == 2638
        and (scanpy.get("final_shape") or {}).get("n_vars") == 1838
        and scanpy.get("artifact_count") == 9
    )
    checks = {
        "public_demo_cases": len(runs) == len(cases) and bool(cases),
        "pbmc3k_workflow_contract": bool(nodes) and bool(contract.get("edges")),
        "pbmc3k_step_script": PBMC3K_STEP.is_file(),
        "code_workbench_hero_recorded": hero_ok,
        "hidden_parameter_case": parameter_ok,
        "scanpy_pbmc3k_recorded": scanpy_ok,
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "private_data_required": False,
        "demo_cases": [case["case_id"] for case in cases],
        "plugin_runs": [run.run_id for run in runs],
        "code_workbench_hero": {
            "case_id": hero.get("case_id"),
            "bad_proposal": (hero_results.get("bad_proposal") or {}).get("status"),
            "good_proposal": (hero_results.get("good_proposal") or {}).get("status"),
        },
        "hidden_parameter": {
            "case_id": parameter.get("case_id"),
            "hidden_critical": (parameter.get("actual") or {}).get("hidden_critical") or [],
        },
        "scanpy_pbmc3k": {
            "case_id": scanpy.get("case_id"),
            "status": scanpy.get("status"),
            "final_shape": scanpy.get("final_shape"),
            "artifact_count": scanpy.get("artifact_count"),
        },
        "pbmc3k_tool": (
            str(nodes[0].get("code_release_id") or "") if nodes else ""
        ),
        "optional_backends": {
            "bm25": "sqlite FTS5 / optional backend",
            "paradedb": "optional, not required for this demo",
        },
    }


def main() -> int:
    report = run_demo()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
