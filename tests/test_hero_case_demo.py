"""Single-command hero-case demo tests."""
from __future__ import annotations

import unittest

from scripts.run_hero_case_demo import run_demo


class HeroCaseDemoTests(unittest.TestCase):
    def test_recorded_demo_has_three_evidence_layers(self):
        report = run_demo()
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["mode"], "recorded")
        self.assertEqual(report["code_workbench"]["bad_proposal"], "failed")
        self.assertEqual(report["code_workbench"]["good_proposal"], "passed")
        self.assertEqual(report["hidden_parameter"]["hidden_critical"], ["THRESHOLD"])
        self.assertEqual(report["scanpy_pbmc3k"]["final_shape"]["n_obs"], 2638)
        self.assertEqual(report["scanpy_pbmc3k"]["artifact_count"], 9)


if __name__ == "__main__":
    unittest.main()
