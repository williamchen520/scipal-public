"""P2-1: bio assertions in the deterministic harness evaluator."""

from __future__ import annotations

import unittest

from services.harness.evaluator import evaluate_one


class HarnessBioAssertionsTest(unittest.TestCase):
    def test_metric_range(self):
        result = evaluate_one({"kind": "metric_range", "path": "metrics.qc.passing", "min": 0.8}, {"metrics": {"qc": {"passing": 0.9}}})
        self.assertTrue(result.passed)

    def test_artifact_sha256(self):
        actual = {"artifact_refs": [{"artifact_id": "a1", "sha256": "abc", "role": "output"}]}
        self.assertTrue(evaluate_one({"kind": "artifact_sha256", "artifact_id": "a1", "expected": "abc"}, actual).passed)
        self.assertFalse(evaluate_one({"kind": "artifact_sha256", "artifact_id": "a1", "expected": "other"}, actual).passed)

    def test_artifact_role(self):
        actual = {"artifact_refs": [{"artifact_id": "a1", "sha256": "abc", "role": "output"}]}
        self.assertTrue(evaluate_one({"kind": "artifact_role", "artifact_id": "a1", "expected": "output"}, actual).passed)

    def test_evidence_source(self):
        actual = {"evidence_refs": [{"source_kind": "computed", "anchor": {"run_id": "r1"}}]}
        self.assertTrue(evaluate_one({"kind": "evidence_source", "expected": "computed"}, actual).passed)
        self.assertFalse(evaluate_one({"kind": "evidence_source", "expected": "literature"}, actual).passed)


if __name__ == "__main__":
    unittest.main()
