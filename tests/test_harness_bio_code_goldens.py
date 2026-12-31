"""H3: local-only BioAgent code goldens through Harness replay/compare."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from services.agents.bio_code import (
    CodeAuthoringRequest,
    CodeRepairRequest,
    LocalCodeAuthoringProvider,
)
from services.harness.contracts import Snapshot, TrialSpec
from services.harness.evaluator import evaluate
from services.harness.service import TrialService
from tests.test_harness_core import FakeStore

FIXTURES = Path(__file__).parent / "fixtures" / "code_capability"


class HarnessBioCodeGoldenTest(unittest.TestCase):
    def _run_case(self, case: dict, *, replay: bool) -> tuple[dict, bool]:
        provider = LocalCodeAuthoringProvider(
            lambda query, top_k, hits=case["hits"]: hits,
            lambda system, user, completion=case["completion"]: json.dumps(completion),
        )
        if case["operation"] == "repair":
            proposal = provider.repair(CodeRepairRequest(
                task=case["task"],
                logs=case["logs"],
                target_paths=tuple(case["target_paths"]),
            ))
        else:
            request = CodeAuthoringRequest(
                task=case["task"],
                target_paths=tuple(case["target_paths"]),
            )
            proposal = (
                provider.propose_tests(request)
                if case["operation"] == "propose_tests"
                else provider.propose(request)
            )
        actual = {
            "provider": proposal.provider,
            "status": proposal.status,
            "task": proposal.task,
            "file_count": len(proposal.files),
            "file_paths": [str(item.get("path") or "") for item in proposal.files],
        }
        results = evaluate(tuple(case["assertions"]), actual)
        passed = all(item.passed for item in results)
        self.assertTrue(passed, results)
        if replay:
            store = FakeStore()
            service = TrialService(store)
            trial = TrialSpec(
                trial_id=f"golden_{case['id']}",
                name=case["id"],
                assertions=tuple(case["assertions"]),
            )
            service.create_trial(trial)
            service.create_snapshot(Snapshot(
                snapshot_id=f"snap_{case['id']}",
                dataset_hash="sha256:code-capability-golden",
                image_digest="sha256:local-code-provider",
            ))
            run = service.submit(
                trial.trial_id,
                snapshot_id=f"snap_{case['id']}",
                idempotency_key=case["id"],
            )
            done = service.execute(run.run_id, actual)
            self.assertEqual(done.status, "completed")
            replayed = service.replay(done.run_id, actual)
            self.assertEqual(replayed.status, "completed")
            diff = service.compare(done.run_id, replayed.run_id)
            self.assertTrue(diff["same_status"])
            self.assertEqual(diff["changed_assertions"], 0)
        return actual, passed

    def test_local_code_goldens_replay_and_compare(self) -> None:
        fixture = json.loads(
            (FIXTURES / "harness_goldens.json").read_text(encoding="utf-8")
        )
        self.assertTrue(fixture["contract_version"])
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                self._run_case(case, replay=True)

    def test_previous_golden_version_remains_compatible(self) -> None:
        fixture = json.loads(
            (FIXTURES / "harness_goldens_v1.json").read_text(encoding="utf-8")
        )
        self.assertTrue(fixture["contract_version"])
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                self._run_case(case, replay=True)

    def test_golden_quality_metrics_meet_thresholds(self) -> None:
        fixture = json.loads(
            (FIXTURES / "harness_goldens.json").read_text(encoding="utf-8")
        )
        cases = fixture["cases"]
        pairs = [self._run_case(case, replay=False) for case in cases]
        case_pass_rate = sum(1 for _actual, passed in pairs if passed) / len(cases)
        file_path_exact_rate = sum(
            1
            for case, (actual, _passed) in zip(cases, pairs)
            if actual["file_paths"] == case["expected"]["file_paths"]
        ) / len(cases)
        provider_match_rate = sum(
            1
            for case, (actual, _passed) in zip(cases, pairs)
            if actual["provider"] == case["expected"]["provider"]
        ) / len(cases)
        thresholds = fixture["quality_thresholds"]
        self.assertGreaterEqual(case_pass_rate, thresholds["case_pass_rate"])
        self.assertGreaterEqual(file_path_exact_rate, thresholds["file_path_exact_rate"])
        self.assertGreaterEqual(provider_match_rate, thresholds["provider_match_rate"])


if __name__ == "__main__":
    unittest.main()
