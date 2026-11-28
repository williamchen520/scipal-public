"""Tests for Harness H1a contracts and evaluator."""
from __future__ import annotations

import unittest
from pathlib import Path

from services.harness.contracts import TrialSpec
from services.harness.evaluator import evaluate

ROOT = Path(__file__).resolve().parent.parent


class HarnessContractsTest(unittest.TestCase):
    def test_exact_and_range(self):
        results = evaluate(
            (
                {"name": "mapping", "kind": "range", "path": "metrics.mapping_rate", "min": 0.8},
                {"name": "label", "kind": "exact", "path": "label", "expected": "ok"},
            ),
            {"metrics": {"mapping_rate": 0.91}, "label": "ok"},
        )
        self.assertTrue(all(item.passed for item in results))

    def test_range_fails(self):
        result = evaluate(
            ({"name": "mapping", "kind": "range", "path": "mapping_rate", "min": 0.8},),
            {"mapping_rate": 0.41},
        )[0]
        self.assertFalse(result.passed)

    def test_contract_requires_ids(self):
        with self.assertRaises(ValueError):
            TrialSpec("", "x")

    def test_core_does_not_import_business(self):
        for path in (ROOT / "services" / "harness").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for forbidden in ("services.claims", "services.review", "services.arbitration", "services.watch"):
                self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()
