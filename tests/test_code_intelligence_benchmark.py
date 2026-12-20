"""C10 Code Intelligence benchmark tests."""
from __future__ import annotations

import unittest

from scripts.bench_code_intelligence import run_benchmark


class CodeIntelligenceBenchmarkTest(unittest.TestCase):
    def test_golden_tasks_metrics(self):
        result = run_benchmark(human_review_seconds=12.5)
        self.assertEqual(len(result["cases"]), 3)
        self.assertTrue(all(item["passed"] for item in result["cases"]))
        metrics = result["metrics"]
        self.assertEqual(metrics["case_pass_rate"], 1.0)
        self.assertEqual(metrics["api_compatibility_rate"], 1.0)
        self.assertEqual(metrics["test_pass_rate"], 1.0)
        self.assertGreaterEqual(metrics["mean_latency_ms"], 0)
        self.assertGreaterEqual(metrics["mean_tokens_est"], 0)
        self.assertEqual(metrics["human_review_seconds"], 12.5)


if __name__ == "__main__":
    unittest.main()
