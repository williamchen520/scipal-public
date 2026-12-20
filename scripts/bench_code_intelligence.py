#!/usr/bin/env python3
"""C10 deterministic benchmark for Code Intelligence golden tasks."""
from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from code_rag.code_intelligence import CodeIntelligence
from code_rag.compatibility_gate import evaluate_compatibility
from code_rag.package_profile import PackageProfile
from code_rag.refactor_plan import build_refactor_plan

DEFAULT_GOLDEN = ROOT / "eval" / "code_intelligence" / "golden_tasks.json"


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _sample(root: Path) -> None:
    _write(root, "pyproject.toml", "[project]\nname = 'bio-demo'\nversion = '1.0.0'\n")
    _write(root, "LICENSE", "MIT License\nPermission is hereby granted, free of charge\n")
    _write(root, "src/bio_demo/__init__.py", "__all__ = ['run']\n")
    _write(root, "src/bio_demo/core.py", "def helper():\n    return 1\n\ndef run():\n    return helper()\n")
    _write(root, "tests/test_core.py", "from bio_demo.core import run\n\ndef test_run():\n    assert run() == 1\n")


def _profile(names: list[str], version: str) -> PackageProfile:
    return PackageProfile(
        package_name="demo", version=version, language="python",
        public_api=tuple({"name": name, "kind": "function", "path": "demo/__init__.py"} for name in names),
    )


def run_benchmark(golden_path: str | Path = DEFAULT_GOLDEN, human_review_seconds: float | None = None) -> dict[str, Any]:
    golden = json.loads(Path(golden_path).read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = []
    token_totals: list[int] = []
    latencies: list[float] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _sample(root)
        tools = CodeIntelligence(root, snapshot_id="bench", commit="bench")

        started = time.perf_counter()
        search = tools.symbol_search("run")
        impact = tools.refactor_impact("run")
        context = tools.compose_context(["run"], budget_tokens=100)
        latency = (time.perf_counter() - started) * 1000
        actual = {
            "public_api": [item["name"] for item in tools.profile.public_api],
            "callers": [item["node"]["name"] for item in impact["callers"]],
            "tests": impact["tests"],
        }
        expected = golden["understanding"]
        tokens = int(context["used_tokens_est"])
        cases.append({
            "id": "package_understanding", "kind": "understanding",
            "passed": actual == expected, "expected": expected, "actual": actual,
            "latency_ms": round(latency, 2), "tokens_est": tokens,
            "search_hits": len(search["hits"]),
        })
        token_totals.append(tokens)
        latencies.append(latency)

        started = time.perf_counter()
        plan = build_refactor_plan(
            tools, "split", source="src/bio_demo/core.py",
            parts={"src/bio_demo/run.py": ["run"], "src/bio_demo/helper.py": ["helper"]},
        )
        latency = (time.perf_counter() - started) * 1000
        actual = {
            "operation": plan["operation"], "shim_exports": plan["shim"]["exports"],
            "tests": plan["tests"],
        }
        expected = golden["split"]
        tokens = math.ceil(len(json.dumps(plan, ensure_ascii=False)) / 4)
        cases.append({
            "id": "split_refactor", "kind": "split",
            "passed": actual == expected, "expected": expected, "actual": actual,
            "latency_ms": round(latency, 2), "tokens_est": tokens,
        })
        token_totals.append(tokens)
        latencies.append(latency)

        started = time.perf_counter()
        before = _profile(["run", "helper"], "1.0.0")
        breaking = evaluate_compatibility(
            before, _profile(["run"], "2.0.0"),
            tests={"suite": True}, golden={"golden": True},
        )
        compatible = evaluate_compatibility(
            before, _profile(["run", "helper", "execute"], "1.1.0"),
            tests={"suite": True}, golden={"golden": True},
        )
        latency = (time.perf_counter() - started) * 1000
        expected = golden["api_upgrade"]
        expected_verdicts = [expected["breaking_verdict"], expected["compatible_verdict"]]
        actual_verdicts = [breaking["verdict"], compatible["verdict"]]
        tokens = math.ceil(len(json.dumps([breaking, compatible], ensure_ascii=False)) / 4)
        cases.append({
            "id": "api_upgrade", "kind": "api_upgrade",
            "passed": actual_verdicts == expected_verdicts,
            "expected": expected_verdicts, "actual": actual_verdicts,
            "latency_ms": round(latency, 2), "tokens_est": tokens,
        })
        token_totals.append(tokens)
        latencies.append(latency)
        test_checks = [breaking["tests"], compatible["tests"]]
        passed_tests = sum(1 for item in test_checks if item["passed"])
        total_tests = sum(max(1, int(item["total"])) for item in test_checks)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "cases": cases,
        "metrics": {
            "case_pass_rate": round(sum(1 for item in cases if item["passed"]) / max(1, len(cases)), 4),
            "api_compatibility_rate": round(
                sum(1 for a, b in zip(actual_verdicts, expected_verdicts) if a == b)
                / max(1, len(expected_verdicts)), 4,
            ),
            "test_pass_rate": round(passed_tests / max(1, total_tests), 4),
            "mean_latency_ms": round(sum(latencies) / max(1, len(latencies)), 2),
            "mean_tokens_est": round(sum(token_totals) / max(1, len(token_totals)), 2),
            "human_review_seconds": human_review_seconds,
        },
    }


def _summary(result: dict[str, Any], output: Path | None = None) -> str:
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden", default=str(DEFAULT_GOLDEN))
    parser.add_argument("--output", default="")
    parser.add_argument("--human-review-seconds", type=float, default=None)
    args = parser.parse_args()
    result = run_benchmark(args.golden, human_review_seconds=args.human_review_seconds)
    output = Path(args.output) if args.output else None
    print(_summary(result, output), end="")
    return 0 if result["metrics"]["case_pass_rate"] == 1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
