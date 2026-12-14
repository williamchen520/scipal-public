"""Direct psycopg.connect guard (W4 H3)."""
from __future__ import annotations

import unittest

from scripts.check_direct_pg import violations


class DirectPgGuardTest(unittest.TestCase):
    def test_new_file_fails(self):
        self.assertTrue(violations({"services/new.py": 1}, {}))

    def test_count_growth_fails(self):
        self.assertTrue(violations({"a.py": 2}, {"a.py": 1}))

    def test_baseline_allows_equal_or_lower(self):
        self.assertEqual(violations({"a.py": 1}, {"a.py": 1}), [])
        self.assertEqual(violations({}, {"a.py": 1}), [])


if __name__ == "__main__":
    unittest.main()
