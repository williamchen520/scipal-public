"""P0: Harness live code-model quality regression tests."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from services.agents.bio_code import CodeProposal
from services.harness.adapters import CodeModelAdapter
from services.harness.code_model_regression import (
    CodeModelQualityError,
    quality_metrics,
    run_code_model_quality_regression,
)
from services.harness.contracts import TrialSpec
from tests.test_harness_core import FakeStore


class _Provider:
    provider = "local_model"
    model = "deepseek-chat"

    def __init__(self, *, fail: bool = False, out_of_scope: bool = False):
        self.fail = fail
        self.out_of_scope = out_of_scope

    def propose(self, request):
        if self.fail:
            raise RuntimeError("provider unavailable")
        path = "src/other.py" if self.out_of_scope else request.target_paths[0]
        return CodeProposal(
            proposal_id="prop_quality",
            task=request.task,
            base_snapshot=request.base_snapshot,
            summary="quality proposal",
            files=({"path": path, "content": "x = 1\n"},),
            citations=("E1",),
        )


class _RepairProvider(_Provider):
    def __init__(self):
        super().__init__()
        self.repair_logs: list[str] = []

    def propose(self, request):
        return CodeProposal(
            proposal_id="prop_broken",
            task=request.task,
            base_snapshot=request.base_snapshot,
            summary="broken proposal",
            files=({"path": request.target_paths[0], "content": "broken = 1\n"},),
            citations=("E1",),
        )

    def repair(self, request):
        self.repair_logs.append(request.logs)
        return CodeProposal(
            proposal_id="prop_repaired",
            task=request.task,
            base_snapshot=request.base_snapshot,
            summary="repaired proposal",
            files=({"path": request.target_paths[0], "content": "fixed = 1\n"},),
            citations=("E1",),
        )


def _tasks(count: int = 3) -> list[dict]:
    return [
        {
            "task_id": f"q-{index}",
            "task": f"edit file {index}",
            "target_paths": [f"src/mod_{index}.py"],
            "top_k": 2,
        }
        for index in range(count)
    ]


def _tasks_file(root: Path, tasks: list[dict]) -> Path:
    path = root / "tasks.jsonl"
    path.write_text(
        "".join(json.dumps(task) + "\n" for task in tasks),
        encoding="utf-8",
    )
    return path


class CodeModelAdapterTests(unittest.TestCase):
    def test_adapter_returns_provider_and_test_facts(self):
        task = _tasks(1)[0]
        adapter = CodeModelAdapter(
            _Provider(),
            task_loader=lambda _trial, _snapshot: task,
            test_runner=lambda _proposal, _task: {"status": "passed", "exit_code": 0},
        )
        result = adapter.execute(TrialSpec(
            "t1", "quality", fixture_ref="q-0", assertions=(),
        ))
        self.assertEqual(result.actual["status"], "proposed")
        self.assertEqual(result.actual["provider"], "local_model")
        self.assertEqual(result.actual["model"], "deepseek-chat")
        self.assertTrue(result.actual["target_scope_ok"])
        self.assertTrue(result.actual["tests_passed"])
        self.assertEqual(result.actual["failure_stage"], "")
        self.assertEqual(
            [event.kind for event in result.trace],
            ["code_model_provider", "code_model_tests"],
        )

    def test_provider_failure_is_localized(self):
        task = _tasks(1)[0]
        adapter = CodeModelAdapter(
            _Provider(fail=True),
            task_loader=lambda _trial, _snapshot: task,
            test_runner=lambda _proposal, _task: {"status": "passed"},
        )
        result = adapter.execute(TrialSpec("t1", "quality"))
        self.assertEqual(result.actual["status"], "error")
        self.assertEqual(result.actual["failure_stage"], "provider")
        self.assertIn("provider unavailable", result.actual["error"])

    def test_test_failure_is_localized_and_scope_is_checked(self):
        task = _tasks(1)[0]
        adapter = CodeModelAdapter(
            _Provider(out_of_scope=True),
            task_loader=lambda _trial, _snapshot: task,
            test_runner=lambda _proposal, _task: {"status": "failed", "exit_code": 1},
        )
        result = adapter.execute(TrialSpec("t1", "quality"))
        self.assertFalse(result.actual["target_scope_ok"])
        self.assertEqual(result.actual["failure_stage"], "tests")
        self.assertFalse(result.actual["tests_passed"])

    def test_repair_reruns_tests_and_records_initial_and_final_status(self):
        task = _tasks(1)[0]
        provider = _RepairProvider()
        runs = []

        def runner(proposal, _task):
            content = proposal.files[0]["content"]
            runs.append(proposal.proposal_id)
            if content.startswith("broken"):
                return {
                    "status": "failed",
                    "exit_code": 1,
                    "stderr": "NameError: name 'broken' is not defined",
                }
            return {"status": "passed", "exit_code": 0}

        adapter = CodeModelAdapter(
            provider,
            task_loader=lambda _trial, _snapshot: task,
            test_runner=runner,
            max_repairs=1,
        )
        result = adapter.execute(TrialSpec("t1", "quality"))
        self.assertEqual(runs, ["prop_broken", "prop_repaired"])
        self.assertEqual(result.actual["initial_test_status"], "failed")
        self.assertEqual(result.actual["test_status"], "passed")
        self.assertEqual(result.actual["repair_attempts"], 1)
        self.assertEqual(result.actual["repair_error"], "")
        self.assertEqual(result.actual["failure_stage"], "")
        self.assertIn("NameError", provider.repair_logs[0])

    def test_repair_exhaustion_keeps_test_failure_stage(self):
        task = _tasks(1)[0]
        provider = _RepairProvider()
        adapter = CodeModelAdapter(
            provider,
            task_loader=lambda _trial, _snapshot: task,
            test_runner=lambda _proposal, _task: {"status": "failed", "exit_code": 1},
            max_repairs=2,
        )
        result = adapter.execute(TrialSpec("t1", "quality"))
        self.assertEqual(result.actual["initial_test_status"], "failed")
        self.assertEqual(result.actual["test_status"], "failed")
        self.assertEqual(result.actual["repair_attempts"], 2)
        self.assertEqual(result.actual["failure_stage"], "tests")
        self.assertEqual(len(provider.repair_logs), 2)


class CodeModelQualityRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.tasks = _tasks(3)
        self.tasks_path = _tasks_file(self.base, self.tasks)
        self.baseline = {
            "provider": "local_model",
            "model": "deepseek-chat",
            "temperature": 0.0,
            "thresholds": {
                "success_rate": 1.0,
                "citation_rate": 1.0,
                "target_scope_rate": 1.0,
                "test_executed_rate": 1.0,
                "test_pass_rate": 0.66,
            },
            "max_mean_latency_ms": 30000,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, provider=None, runner=None):
        return run_code_model_quality_regression(
            provider or _Provider(),
            tasks_path=self.tasks_path,
            baseline=self.baseline,
            store=FakeStore(),
            test_runner=runner or (
                lambda _proposal, _task: {"status": "passed", "exit_code": 0}
            ),
        )

    def test_three_tasks_create_per_task_and_suite_runs(self):
        report = self._run()
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["metrics"]["cases"], 3)
        self.assertEqual(report["metrics"]["test_pass_rate"], 1.0)
        self.assertEqual(len(report["cases"]), 3)
        self.assertTrue(report["suite_run_id"])
        self.assertTrue(report["snapshot_id"].startswith("cmq_"))
        self.assertEqual(report["model_ref"], "local_model:deepseek-chat")
        self.assertTrue(all(item["passed"] for item in report["suite_assertions"]))
        self.assertTrue(report["suite_replay_same"])
        self.assertTrue(report["cases_replay_same"])
        self.assertTrue(report["suite_replay_run_id"])
        self.assertTrue(all(case["replay_same"] for case in report["cases"]))
        self.assertTrue(all(case["replay_run_id"] for case in report["cases"]))

    def test_quality_threshold_failure_is_suite_failed(self):
        report = self._run(
            runner=lambda _proposal, _task: {"status": "failed", "exit_code": 1}
        )
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["metrics"]["test_pass_rate"], 0.0)
        self.assertTrue(all(case["failure_stage"] == "tests" for case in report["cases"]))
        self.assertFalse(report["suite_assertions"][-2]["passed"])

    def test_provider_failure_is_recorded_in_cases_and_metrics(self):
        report = self._run(provider=_Provider(fail=True))
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["metrics"]["success_rate"], 0.0)
        self.assertTrue(all(case["failure_stage"] == "provider" for case in report["cases"]))

    def test_provider_and_model_must_match_baseline(self):
        provider = _Provider()
        provider.model = "other-model"
        with self.assertRaises(CodeModelQualityError) as caught:
            self._run(provider=provider)
        self.assertEqual(caught.exception.code, "model_mismatch")

    def test_metric_aggregation(self):
        metrics = quality_metrics([
            {
                "status": "proposed", "citations_count": 1,
                "target_scope_ok": True, "test_executed": True,
                "tests_passed": True, "latency_ms": 100,
                "estimated_tokens": 10,
            },
            {
                "status": "error", "citations_count": 0,
                "target_scope_ok": False, "test_executed": False,
                "tests_passed": False, "latency_ms": 300,
                "estimated_tokens": 30,
            },
        ])
        self.assertEqual(metrics["success_rate"], 0.5)
        self.assertEqual(metrics["test_pass_rate"], 0.5)
        self.assertEqual(metrics["mean_latency_ms"], 200.0)
        self.assertEqual(metrics["mean_estimated_tokens"], 20.0)

    def test_baseline_max_repairs_is_applied_and_recorded(self):
        baseline = dict(self.baseline, max_repairs=1)
        report = run_code_model_quality_regression(
            _RepairProvider(),
            tasks_path=self.tasks_path,
            baseline=baseline,
            store=FakeStore(),
            test_runner=lambda proposal, _task: {
                "status": (
                    "passed" if proposal.proposal_id == "prop_repaired" else "failed"
                ),
                "exit_code": 0 if proposal.proposal_id == "prop_repaired" else 1,
            },
        )
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["max_repairs"], 1)
        self.assertEqual(report["metrics"]["test_pass_rate"], 1.0)
        self.assertTrue(all(case["repair_attempts"] == 1 for case in report["cases"]))
        self.assertTrue(all(case["initial_test_status"] == "failed" for case in report["cases"]))
        self.assertTrue(all(case["test_status"] == "passed" for case in report["cases"]))


if __name__ == "__main__":
    unittest.main()
