"""Fail-first checker tests."""

from __future__ import annotations

import unittest

from scripts.fail_first_check import module_for, new_tests

DIFF = """+++ b/tests/test_demo.py
@@ -0,0 +1,3 @@
+def test_repro():
+    assert False
+def test_second():
"""


class FailFirstTests(unittest.TestCase):
    def test_new_tests(self) -> None:
        self.assertEqual(
            new_tests(DIFF),
            [("tests/test_demo.py", "test_repro"), ("tests/test_demo.py", "test_second")],
        )

    def test_module_for(self) -> None:
        self.assertEqual(module_for("tests/test_demo.py"), "tests.test_demo")


if __name__ == "__main__":
    unittest.main()
