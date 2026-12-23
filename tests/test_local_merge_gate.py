"""Local merge gate report verification tests."""
from __future__ import annotations

import unittest

from scripts.local_merge_gate import verify_report


class LocalMergeGateTests(unittest.TestCase):
    def test_valid_report(self):
        report = {
            "status": "passed",
            "commit": "abc",
            "tree": "tree",
            "tests_run": 2959,
        }
        self.assertEqual(verify_report(report, commit="abc", tree="tree", clean=True), [])

    def test_rejects_stale_and_dirty(self):
        report = {
            "status": "passed",
            "commit": "old",
            "tree": "tree",
            "tests_run": 2959,
        }
        errors = verify_report(report, commit="abc", tree="tree", clean=False)
        self.assertTrue(any("commit" in item for item in errors))
        self.assertTrue(any("dirty" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
