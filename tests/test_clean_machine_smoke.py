"""P0.7 clean-machine smoke checks."""

from __future__ import annotations

import unittest

from scripts.clean_machine_smoke import run_smoke


class CleanMachineSmokeTest(unittest.TestCase):
    def test_clean_export_runs_bootstrap_public_demo_and_health(self):
        report = run_smoke()
        self.assertTrue(report["ok"], report)
        self.assertGreater(report["files"], 0)
        for name in ("config_template", "bootstrap_smoke", "public_demo", "flask_health"):
            self.assertTrue(report["steps"][name]["ok"], name)


if __name__ == "__main__":
    unittest.main()
