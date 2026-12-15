"""W8: product workbench static acceptance."""

from __future__ import annotations

import unittest

from scripts.bio_workbench_acceptance import check_static


class BioWorkbenchAcceptanceTest(unittest.TestCase):
    def test_static_contract(self):
        result = check_static()
        self.assertTrue(result["ok"], result)
        self.assertTrue(all(item["exists"] for item in result["files"]))
        self.assertTrue(all(item["exists"] for item in result["routes"]))
        self.assertEqual(result["b4_gate"]["status"], "pre_research")


if __name__ == "__main__":
    unittest.main()
