#!/usr/bin/env python3
"""W8: Bio Case Workbench product-layer acceptance checks."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.harness.bio_acceptance import pre_research_gate

REQUIRED_FILES = [
    "web/src/views/BioCaseList.vue",
    "web/src/views/BioCaseCockpit.vue",
    "web/src/views/BioPlan.vue",
    "web/src/views/BioRun.vue",
    "web/src/views/BioReport.vue",
    "web/src/views/BioCodeWorkbench.vue",
    "web/src/views/BioSites.vue",
    "web/src/api/bio.ts",
]
REQUIRED_ROUTES = [
    ("/api/bio/cases", ("GET",)),
    ("/api/bio/cases/<case_id>/runs", ("GET",)),
    ("/api/bio/task-graphs/<task_graph_id>/approve", ("POST",)),
    ("/api/bio/runs/<run_id>", ("GET",)),
    ("/api/bio/runs/<run_id>/computed-evidence", ("POST",)),
    ("/api/bio/reports/<report_id>/signoff", ("POST",)),
    ("/api/bio/cases/<case_id>/mode", ("POST",)),
    ("/api/bio/code-workspaces/<code_workspace_id>/derivations", ("GET",)),
    ("/api/bio/tool-releases", ("GET",)),
]
API_TEST_MODULES = [
    "tests.test_bio_cases",
    "tests.test_bio_case_routes",
    "tests.test_bio_read_models_routes",
    "tests.test_bio_run_detail_routes",
    "tests.test_bio_report_routes",
    "tests.test_bio_modes",
    "tests.test_bio_code_workspaces_routes",
    "tests.test_bio_tool_release_routes",
    "tests.test_bio_evidence",
]


def check_static() -> dict[str, Any]:
    files = [{"path": path, "exists": (ROOT / path).exists()} for path in REQUIRED_FILES]
    architecture = json.loads((ROOT / "ARCHITECTURE.json").read_text(encoding="utf-8"))
    routes = {(entry.get("rule"), tuple(entry.get("methods") or ())) for entry in architecture.get("api", {}).get("endpoints", [])}
    route_checks = [{"rule": rule, "methods": list(methods), "exists": (rule, methods) in routes} for rule, methods in REQUIRED_ROUTES]
    b4 = pre_research_gate(ROOT / "docs/plans/bio-agent/00-execution-plan.json")
    return {"ok": bool(all(item["exists"] for item in files) and all(item["exists"] for item in route_checks) and b4["ok"]),
            "files": files, "routes": route_checks, "b4_gate": b4}


def run_api_tests() -> dict[str, Any]:
    result = subprocess.run([sys.executable, "-m", "unittest", *API_TEST_MODULES], cwd=str(ROOT), text=True, capture_output=True)
    return {"ok": result.returncode == 0, "modules": API_TEST_MODULES, "tail": (result.stdout + result.stderr)[-4000:]}


def run_web_tests() -> dict[str, Any]:
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        return {"ok": False, "error": "npm not found"}
    result = subprocess.run([npm, "test"], cwd=str(ROOT / "web"), text=True, capture_output=True)
    return {"ok": result.returncode == 0, "tail": (result.stdout + result.stderr)[-4000:]}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="")
    parser.add_argument("--skip-web", action="store_true")
    args = parser.parse_args()
    report = {"static": check_static(), "api_tests": run_api_tests()}
    if not args.skip_web:
        report["web_tests"] = run_web_tests()
    report["ok"] = bool(report["static"]["ok"] and report["api_tests"]["ok"] and (args.skip_web or report["web_tests"]["ok"]))
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
