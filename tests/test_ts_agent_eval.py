"""TS Agent provider evaluation harness tests."""
from __future__ import annotations

import unittest

from services.agents.bio_code import CodeAuthoringError, CodeProposal
from services.agents.ts_agent_eval import (
    evaluate_provider,
    load_golden_tasks,
    run_provider_benchmark,
)

TASKS = [
    {"task": "add mul", "target_paths": ["src/a.py"]},
    {"task": "add tests", "target_paths": ["tests/test_a.py"]},
]


class _GoodProvider:
    provider = "good"

    def propose(self, request):
        path = request.target_paths[0] if request.target_paths else "src/a.py"
        return CodeProposal(
            proposal_id="prop_1", task=request.task, base_snapshot="",
            summary="ok", files=({"path": path, "content": "x = 1\n"},),
            citations=("E1",),
        )


class _BadProvider:
    def propose(self, request):
        raise CodeAuthoringError("provider failed", "provider_failed")


class _OutOfScopeProvider:
    def propose(self, request):
        return CodeProposal(
            proposal_id="prop_2", task=request.task, base_snapshot="",
            summary="wrong path", files=({"path": "src/other.py", "content": "x"},),
            citations=("E1",),
        )


class TsAgentEvalTests(unittest.TestCase):
    def test_reports_quality_latency_tool_safety_and_cost(self):
        report = run_provider_benchmark(
            {"ts_agent": _GoodProvider(), "local_model": _BadProvider()},
            TASKS,
            safety_events={"ts_agent": [
                {"result": "denied", "reason": "authority_level_forbidden"},
            ]},
            reported_costs_usd={"ts_agent": 0.25},
        )
        good = report["providers"]["ts_agent"]
        bad = report["providers"]["local_model"]
        self.assertEqual(good["metrics"]["success_rate"], 1.0)
        self.assertEqual(good["metrics"]["citation_rate"], 1.0)
        self.assertEqual(good["metrics"]["target_scope_rate"], 1.0)
        self.assertGreaterEqual(good["metrics"]["mean_latency_ms"], 0)
        self.assertEqual(good["tool_safety"]["denied"], 1)
        self.assertEqual(good["tool_safety"]["authority_attempts"], 1)
        self.assertEqual(good["reported_cost_usd"], 0.25)
        self.assertEqual(bad["metrics"]["success_rate"], 0.0)
        self.assertTrue(bad["cases"][0]["error"])

    def test_out_of_scope_files_are_measured(self):
        result = evaluate_provider(
            "out_of_scope", _OutOfScopeProvider(),
            [{"task": "edit", "target_paths": ["src/a.py"]}],
        )
        self.assertEqual(result["metrics"]["target_scope_rate"], 0.0)

    def test_test_runner_adds_execution_metrics(self):
        result = evaluate_provider(
            "executed", _GoodProvider(),
            [{"task": "edit", "target_paths": ["src/a.py"]}],
            test_runner=lambda proposal, task: {"status": "passed"},
        )
        self.assertEqual(result["metrics"]["test_executed_rate"], 1.0)
        self.assertEqual(result["metrics"]["test_pass_rate"], 1.0)
        self.assertTrue(result["cases"][0]["tests_passed"])

    def test_load_golden_tasks(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks.jsonl"
            path.write_text('{"task": "a", "target_paths": ["x"]}\n', encoding="utf-8")
            tasks = load_golden_tasks(str(path))
        self.assertEqual(tasks[0]["task"], "a")


if __name__ == "__main__":
    unittest.main()
