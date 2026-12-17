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

DEMO_CASES = ROOT / "eval" / "plugins" / "demo_cases.json"
PBMC3K_STEP = ROOT / "scripts" / "scanpy_pbmc3k_step.py"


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
    checks = {
        "public_demo_cases": len(runs) == len(cases) and bool(cases),
        "pbmc3k_workflow_contract": bool(nodes) and bool(contract.get("edges")),
        "pbmc3k_step_script": PBMC3K_STEP.is_file(),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "private_data_required": False,
        "demo_cases": [case["case_id"] for case in cases],
        "plugin_runs": [run.run_id for run in runs],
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
