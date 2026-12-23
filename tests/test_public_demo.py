"""P0.4 offline public demo checks."""

from __future__ import annotations

import unittest

from scripts.public_demo import run_demo


class PublicDemoTest(unittest.TestCase):
    def test_public_demo_runs_without_private_data(self):
        report = run_demo()
        self.assertTrue(report["ok"], report)
        self.assertFalse(report["private_data_required"])
        self.assertTrue(report["checks"]["pbmc3k_workflow_contract"])
        self.assertTrue(report["checks"]["code_workbench_hero_recorded"])
        self.assertTrue(report["checks"]["hidden_parameter_case"])
        self.assertEqual(report["hidden_parameter"]["hidden_critical"], ["THRESHOLD"])


if __name__ == "__main__":
    unittest.main()
