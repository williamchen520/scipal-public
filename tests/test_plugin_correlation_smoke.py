"""P0.15 plugin A->B correlation smoke."""

from __future__ import annotations

import unittest

from scripts.plugin_correlation_smoke import run_smoke


class PluginCorrelationSmokeTest(unittest.TestCase):
    def test_plugin_chain_shares_correlation(self):
        report = run_smoke()
        self.assertTrue(report["ok"], report)


if __name__ == "__main__":
    unittest.main()
