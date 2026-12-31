"""H5.6: Harness materialization assertions, adapter and replay comparison."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from code_rag.materializer import compute_bundle_hash
from code_rag.sandbox_validation import SandboxValidationError
from services.harness.adapters import AdapterError, MaterializationAdapter
from services.harness.contracts import Snapshot, TrialRun, TrialSpec
from services.harness.evaluator import evaluate_one
from services.harness.materialization import (
    MATERIALIZATION_ACTUAL_SCHEMA,
    compare_materialization_actuals,
    materialization_assertions,
    materialization_digest,
    materialization_view,
)
from services.harness.runner import TrialRunner
from services.harness.service import TrialService


def _bundle() -> dict:
    payload = {
        "schema": "scipal.runnable_script_bundle.v1",
        "kind": "runnable_script_bundle",
        "package": {"name": "demo", "language": "python"},
        "image": "scipal-app:latest",
        "image_digest": "",
        "environment": {"runtime_image": "scipal-app:latest"},
        "entrypoint": {
            "name": "demo",
            "target": "demo.cli:main",
            "source": "pyproject.toml",
        },
        "entrypoint_status": "auto_single",
        "run_command": ["python", "-m", "demo.cli"],
        "runnable": True,
        "tests": ["tests/test_demo.py"],
        "dependencies": [{
            "name": "numpy",
            "version": "2.0",
            "source": "pyproject.toml",
        }],
        "files": [
            {
                "path": "demo/cli.py",
                "sha256": "a" * 64,
                "size": 10,
                "status": "updated",
            },
            {
                "path": "tests/test_demo.py",
                "sha256": "b" * 64,
                "size": 20,
                "status": "added",
            },
        ],
        "test_status": "not_run",
        "tests_executed": False,
        "execution_verified": False,
    }
    digest = compute_bundle_hash(payload)
    return {
        **payload,
        "bundle_id": "bundle_" + digest[:16],
        "bundle_hash": "sha256:" + digest,
    }


def _validation(bundle: dict | None = None, **overrides) -> dict:
    bundle = bundle or _bundle()
    value = {
        "schema": "scipal.sandbox_validation.v1",
        "kind": "sandbox_validation",
        "status": "passed",
        "failure_code": "",
        "failures": [],
        "bundle_id": bundle["bundle_id"],
        "bundle_hash": bundle["bundle_hash"],
        "image": "scipal-app:latest",
        "image_id": "sha256:" + "d" * 64,
        "dependencies": {
            "status": "passed",
            "failure_code": "",
            "checked": ["numpy"],
            "installed": {"numpy": "2.0"},
            "missing": [],
            "optional_skipped": [],
        },
        "entrypoint": {
            "status": "passed",
            "failure_code": "",
            "executed": True,
            "exit_code": 0,
            "duration_seconds": 0.1,
            "stdout": "ENTRYPOINT_OK\n",
            "stderr": "",
            "command": ["python", "-m", "demo.cli"],
        },
        "tests": {
            "status": "passed",
            "failure_code": "",
            "executed": True,
            "exit_code": 0,
            "duration_seconds": 0.2,
            "stdout": "",
            "stderr": "Ran 1 test in 0.001s\n\nOK\n",
            "command": ["python", "-m", "unittest", "-v", "tests/test_demo.py"],
            "targets": ["tests/test_demo.py"],
        },
        "artifacts": [{
            "path": "entrypoint.txt",
            "size": 12,
            "sha256": "c" * 64,
        }],
        "artifact_dir": "",
        "provenance": {
            "bundle_hash": bundle["bundle_hash"],
            "workspace_files_verified": True,
            "network": "none",
            "host_environment_passed": False,
            "artifact_sha256": "e" * 64,
        },
    }
    value.update(overrides)
    return value


def _actual(bundle: dict | None = None, validation: dict | None = None) -> dict:
    bundle = bundle or _bundle()
    validation = validation or _validation(bundle)
    output = "\n".join(
        str(validation[phase].get(key) or "")
        for phase in ("entrypoint", "tests")
        for key in ("stdout", "stderr")
    )
    return {
        "schema": MATERIALIZATION_ACTUAL_SCHEMA,
        "status": validation["status"],
        "failure_stage": "",
        "failure_code": validation.get("failure_code", ""),
        "bundle": bundle,
        "bundle_id": bundle["bundle_id"],
        "bundle_hash": bundle["bundle_hash"],
        "validation": validation,
        "dependencies": validation["dependencies"],
        "entrypoint": validation["entrypoint"],
        "tests": validation["tests"],
        "artifacts": validation["artifacts"],
        "artifact_paths": [
            item["path"] for item in validation.get("artifacts", [])
        ],
        "output_text": output,
    }


class _Store:
    def __init__(self) -> None:
        self.trials: dict[str, TrialSpec] = {}
        self.snapshots: dict[str, Snapshot] = {}
        self.runs: dict[str, TrialRun] = {}
        self.trace = []

    def create_trial(self, spec: TrialSpec) -> TrialSpec:
        self.trials[spec.trial_id] = spec
        return spec

    def get_trial(self, trial_id: str) -> TrialSpec | None:
        return self.trials.get(trial_id)

    def get_snapshot(self, snapshot_id: str) -> Snapshot | None:
        return self.snapshots.get(snapshot_id)

    def create_run(
        self,
        trial_id: str,
        *,
        snapshot_id: str = "",
        idempotency_key: str = "",
    ) -> TrialRun:
        run_id = f"run_{len(self.runs) + 1}"
        run = TrialRun(run_id, trial_id, "queued", snapshot_id, idempotency_key)
        self.runs[run_id] = run
        return run

    def get_run(self, run_id: str) -> TrialRun | None:
        return self.runs.get(run_id)

    def claim_queued(self, run_id: str = "") -> TrialRun | None:
        for key, run in self.runs.items():
            if run.status == "queued" and (not run_id or key == run_id):
                self.runs[key] = TrialRun(
                    run.run_id, run.trial_id, "running",
                    run.snapshot_id, run.idempotency_key,
                )
                return self.runs[key]
        return None

    def finish_run(
        self,
        run_id: str,
        *,
        status: str,
        result: dict | None = None,
        error: str = "",
        assertions=(),
    ) -> TrialRun:
        run = self.runs[run_id]
        self.runs[run_id] = TrialRun(
            run.run_id,
            run.trial_id,
            status,
            run.snapshot_id,
            run.idempotency_key,
            result or {},
            error,
            tuple(assertions),
        )
        return self.runs[run_id]

    def add_trace(self, run_id: str, event) -> None:
        self.trace.append((run_id, event))


class MaterializationEvaluatorTests(unittest.TestCase):
    def test_file_assertion_requires_verified_workspace_and_expected_paths(self):
        actual = _actual()
        expected = ["demo/cli.py", "tests/test_demo.py"]
        self.assertTrue(evaluate_one({
            "kind": "materialization_files", "expected": expected,
        }, actual).passed)
        self.assertFalse(evaluate_one({
            "kind": "materialization_files", "expected": ["demo/cli.py"],
        }, actual).passed)
        validation = _validation()
        validation["provenance"]["workspace_files_verified"] = False
        self.assertFalse(evaluate_one({
            "kind": "materialization_files", "expected": expected,
        }, _actual(validation=validation)).passed)

    def test_entrypoint_assertion_checks_target_command_and_execution(self):
        actual = _actual()
        self.assertTrue(evaluate_one({
            "kind": "materialization_entrypoint",
            "expected": "demo.cli:main",
        }, actual).passed)
        self.assertFalse(evaluate_one({
            "kind": "materialization_entrypoint",
            "expected": "other.cli:main",
        }, actual).passed)
        validation = _validation()
        validation["entrypoint"]["status"] = "failed"
        self.assertFalse(evaluate_one({
            "kind": "materialization_entrypoint",
            "expected": "demo.cli:main",
        }, _actual(validation=validation)).passed)

    def test_dependency_assertion_requires_installed_and_not_missing(self):
        actual = _actual()
        self.assertTrue(evaluate_one({
            "kind": "materialization_dependencies",
            "expected": ["numpy"],
        }, actual).passed)
        self.assertTrue(evaluate_one({
            "kind": "materialization_dependencies",
        }, actual).passed)
        self.assertFalse(evaluate_one({
            "kind": "materialization_dependencies",
            "expected": ["pandas"],
        }, actual).passed)
        validation = _validation()
        validation["dependencies"]["missing"] = ["numpy"]
        validation["dependencies"]["status"] = "failed"
        self.assertFalse(evaluate_one({
            "kind": "materialization_dependencies",
            "expected": ["numpy"],
        }, _actual(validation=validation)).passed)

    def test_execution_assertion_checks_entrypoint_and_tests(self):
        self.assertTrue(evaluate_one({
            "kind": "materialization_execution",
        }, _actual()).passed)
        validation = _validation()
        validation["tests"]["status"] = "failed"
        self.assertFalse(evaluate_one({
            "kind": "materialization_execution",
        }, _actual(validation=validation)).passed)
        validation = _validation()
        validation["tests"]["status"] = "not_run"
        validation["tests"]["executed"] = False
        self.assertTrue(evaluate_one({
            "kind": "materialization_execution",
            "require_tests": False,
        }, _actual(validation=validation)).passed)

    def test_artifact_assertion_supports_subset_and_exact(self):
        actual = _actual()
        self.assertTrue(evaluate_one({
            "kind": "materialization_artifacts",
            "expected": ["entrypoint.txt", "other.txt"],
            "mode": "subset",
        }, actual).passed)
        self.assertFalse(evaluate_one({
            "kind": "materialization_artifacts",
            "expected": ["entrypoint.txt", "other.txt"],
            "mode": "exact",
        }, actual).passed)
        self.assertTrue(evaluate_one({
            "kind": "materialization_artifacts",
            "expected": ["entrypoint.txt"],
            "mode": "exact",
        }, actual).passed)
        self.assertFalse(evaluate_one({
            "kind": "materialization_artifacts",
            "expected": [],
            "mode": "subset",
        }, actual).passed)

    def test_output_contains_and_not_contains_with_phase(self):
        actual = _actual()
        self.assertTrue(evaluate_one({
            "kind": "output_contains",
            "phase": "entrypoint",
            "expected": "ENTRYPOINT_OK",
        }, actual).passed)
        self.assertFalse(evaluate_one({
            "kind": "output_contains",
            "phase": "entrypoint",
            "expected": "missing",
        }, actual).passed)
        self.assertTrue(evaluate_one({
            "kind": "output_not_contains",
            "phase": "all",
            "expected": "Traceback",
        }, actual).passed)
        validation = _validation()
        validation["tests"]["stderr"] += "Traceback\n"
        self.assertFalse(evaluate_one({
            "kind": "output_not_contains",
            "phase": "tests",
            "expected": ["OK", "Traceback"],
        }, _actual(validation=validation)).passed)

    def test_assertion_builder_creates_standard_contract(self):
        assertions = materialization_assertions(
            files=["demo/cli.py"],
            entrypoint="demo.cli:main",
            dependencies=["numpy"],
            artifacts=["entrypoint.txt"],
            output_contains="ENTRYPOINT_OK",
            output_not_contains="Traceback",
        )
        self.assertEqual(
            [item["kind"] for item in assertions],
            [
                "materialization_files",
                "materialization_entrypoint",
                "materialization_dependencies",
                "materialization_execution",
                "materialization_artifacts",
                "output_contains",
                "output_not_contains",
            ],
        )
        self.assertEqual(assertions[4]["mode"], "subset")
        self.assertEqual(assertions[2]["expected"], ["numpy"])

    def test_replay_view_ignores_volatile_timing_and_stdout(self):
        left = _actual()
        validation = copy.deepcopy(left["validation"])
        validation["entrypoint"]["duration_seconds"] = 9.0
        validation["entrypoint"]["stdout"] = "different output\n"
        validation["tests"]["stderr"] = "Ran 9 tests in 5.0s\n\nOK\n"
        right = _actual(validation=validation)
        self.assertEqual(materialization_digest(left), materialization_digest(right))
        self.assertEqual(materialization_view(left), materialization_view(right))
        compared = compare_materialization_actuals(left, right)
        self.assertTrue(compared["same"])
        self.assertTrue(compared["same_bundle_hash"])
        self.assertEqual(compared["changed_fields"], [])

    def test_replay_compare_detects_execution_and_bundle_changes(self):
        left = _actual()
        validation = _validation()
        validation["status"] = "failed"
        validation["failure_code"] = "entrypoint_failed"
        validation["entrypoint"]["status"] = "failed"
        validation["entrypoint"]["failure_code"] = "entrypoint_failed"
        validation["entrypoint"]["exit_code"] = 7
        right = _actual(validation=validation)
        compared = compare_materialization_actuals(left, right)
        self.assertFalse(compared["same"])
        self.assertTrue(compared["same_bundle_hash"])
        self.assertIn("status", compared["changed_fields"])
        self.assertIn("failure_code", compared["changed_fields"])
        self.assertIn("entrypoint", compared["changed_fields"])

        other_bundle = _bundle()
        other_bundle["bundle_hash"] = "sha256:" + "f" * 64
        other = _actual(bundle=other_bundle, validation=_validation(other_bundle))
        compared = compare_materialization_actuals(left, other)
        self.assertFalse(compared["same_bundle_hash"])
        self.assertIn("bundle_hash", compared["changed_fields"])

    def test_non_materialization_actual_is_not_applicable(self):
        self.assertIsNone(materialization_view({"status": "passed"}))
        self.assertIsNone(
            compare_materialization_actuals({"status": "passed"}, {"status": "failed"})
        )


class MaterializationAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.bundle = _bundle()
        self.context = {
            "bundle": self.bundle,
            "workspace_path": str(self.base / "workspace"),
            "image": "scipal-app:latest",
            "timeout": 30,
        }
        self.fixture = self.base / "materialization.json"
        self.fixture.write_text(
            json.dumps(self.context, ensure_ascii=False), encoding="utf-8"
        )
        self.trial = TrialSpec(
            "t1", "materialization replay", fixture_ref=str(self.fixture)
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_adapter_loads_fixture_and_returns_assertable_actual(self):
        calls = {}

        def validator(bundle, workspace, **kwargs):
            calls.update({
                "bundle": bundle, "workspace": workspace, **kwargs,
            })
            return _validation(bundle)

        result = MaterializationAdapter(validator=validator).execute(self.trial)
        actual = result.actual
        self.assertEqual(actual["schema"], MATERIALIZATION_ACTUAL_SCHEMA)
        self.assertEqual(actual["status"], "passed")
        self.assertEqual(actual["bundle_hash"], self.bundle["bundle_hash"])
        self.assertEqual(actual["artifact_paths"], ["entrypoint.txt"])
        self.assertEqual(calls["workspace"], self.context["workspace_path"])
        self.assertEqual(calls["image"], "scipal-app:latest")
        self.assertEqual(calls["timeout"], 30)
        self.assertTrue(calls["run_entrypoint"])
        self.assertTrue(calls["run_tests"])
        self.assertEqual([event.kind for event in result.trace], ["materialization", "sandbox"])
        self.assertEqual(result.metrics["file_count"], 2)

    def test_preflight_error_is_localized_to_materialization(self):
        def validator(_bundle, _workspace, **_kwargs):
            raise SandboxValidationError(
                "workspace_file_hash_mismatch", "workspace changed"
            )

        result = MaterializationAdapter(validator=validator).execute(self.trial)
        actual = result.actual
        self.assertEqual(actual["status"], "failed")
        self.assertEqual(actual["failure_stage"], "materialization")
        self.assertEqual(actual["failure_code"], "workspace_file_hash_mismatch")
        self.assertFalse(
            actual["validation"]["provenance"]["workspace_files_verified"]
        )
        self.assertFalse(evaluate_one({
            "kind": "materialization_files",
            "expected": ["demo/cli.py", "tests/test_demo.py"],
        }, actual).passed)
        self.assertFalse(evaluate_one({
            "kind": "materialization_execution",
        }, actual).passed)

    def test_execution_failure_is_localized_to_execution(self):
        validation = _validation()
        validation["status"] = "failed"
        validation["failure_code"] = "entrypoint_failed"
        validation["entrypoint"]["status"] = "failed"
        validation["entrypoint"]["failure_code"] = "entrypoint_failed"
        validation["entrypoint"]["exit_code"] = 9
        result = MaterializationAdapter(
            validator=lambda _bundle, _workspace, **_kwargs: validation
        ).execute(self.trial)
        self.assertEqual(result.actual["failure_stage"], "execution")
        self.assertEqual(result.actual["failure_code"], "entrypoint_failed")
        self.assertFalse(evaluate_one({
            "kind": "materialization_execution",
        }, result.actual).passed)

    def test_missing_or_invalid_fixture_fails(self):
        with self.assertRaises(AdapterError):
            MaterializationAdapter().execute(TrialSpec("t", "missing fixture"))
        invalid = self.base / "invalid.json"
        invalid.write_text("[]", encoding="utf-8")
        with self.assertRaises(AdapterError):
            MaterializationAdapter().execute(
                TrialSpec("t", "bad fixture", fixture_ref=str(invalid))
            )
        invalid.write_text("{}", encoding="utf-8")
        with self.assertRaises(AdapterError):
            MaterializationAdapter().execute(
                TrialSpec("t", "missing fields", fixture_ref=str(invalid))
            )


class MaterializationHarnessReplayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.bundle = _bundle()
        self.fixture = self.base / "materialization.json"
        self.fixture.write_text(json.dumps({
            "bundle": self.bundle,
            "workspace_path": str(self.base / "workspace"),
        }), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_two(self, validations):
        store = _Store()
        service = TrialService(store)
        assertions = materialization_assertions(
            files=["demo/cli.py", "tests/test_demo.py"],
            entrypoint="demo.cli:main",
            dependencies=["numpy"],
            artifacts=["entrypoint.txt"],
            artifact_mode="exact",
            output_contains="ENTRYPOINT_OK",
            output_not_contains="Traceback",
        )
        trial = TrialSpec(
            "t1",
            "materialized bundle",
            fixture_ref=str(self.fixture),
            assertions=assertions,
        )
        service.create_trial(trial)
        first = service.submit("t1")
        calls = []

        def validator(bundle, _workspace, **_kwargs):
            calls.append(bundle["bundle_hash"])
            return validations[min(len(calls) - 1, len(validations) - 1)]

        runner = TrialRunner(store, MaterializationAdapter(validator=validator))
        first = runner.run_once(first.run_id)
        replay = service.replay(first.run_id)
        second = runner.run_once(replay.run_id)
        compared = service.compare(first.run_id, second.run_id)
        return first, second, compared, store

    def test_runner_replay_and_compare_keep_materialization_equivalent(self):
        first, second, compared, store = self._run_two([_validation(self.bundle)])
        self.assertEqual(first.status, "completed")
        self.assertEqual(second.status, "completed")
        self.assertTrue(all(item.passed for item in first.assertions))
        self.assertTrue(all(item.passed for item in second.assertions))
        self.assertTrue(compared["same_status"])
        self.assertEqual(compared["changed_assertions"], 0)
        self.assertTrue(compared["materialization"]["same"])
        self.assertTrue(compared["materialization"]["same_bundle_hash"])
        self.assertEqual(compared["materialization"]["changed_fields"], [])
        kinds = [event.kind for _run_id, event in store.trace]
        self.assertIn("materialization", kinds)
        self.assertIn("sandbox", kinds)
        self.assertIn("assertion", kinds)

    def test_replay_compare_detects_execution_regression(self):
        failed = _validation(self.bundle)
        failed["status"] = "failed"
        failed["failure_code"] = "tests_failed"
        failed["tests"]["status"] = "failed"
        failed["tests"]["failure_code"] = "tests_failed"
        failed["tests"]["exit_code"] = 1
        first, second, compared, _store = self._run_two([
            _validation(self.bundle), failed,
        ])
        self.assertEqual(first.status, "completed")
        self.assertEqual(second.status, "failed")
        self.assertFalse(compared["same_status"])
        self.assertGreater(compared["changed_assertions"], 0)
        self.assertFalse(compared["materialization"]["same"])
        self.assertTrue(compared["materialization"]["same_bundle_hash"])
        self.assertIn("status", compared["materialization"]["changed_fields"])
        self.assertIn("tests", compared["materialization"]["changed_fields"])

    def test_runner_localizes_missing_fixture_error(self):
        store = _Store()
        service = TrialService(store)
        trial = TrialSpec(
            "t_missing", "missing fixture",
            fixture_ref=str(self.base / "does-not-exist.json"),
        )
        service.create_trial(trial)
        run = service.submit("t_missing")
        result = TrialRunner(store, MaterializationAdapter()).run_once(run.run_id)
        self.assertEqual(result.status, "failed")
        self.assertIn("materialization fixture", result.error)


if __name__ == "__main__":
    unittest.main()
