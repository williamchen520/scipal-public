"""P1-07: environment-gated tests must be reported as skipped, not hidden."""

from __future__ import annotations

import unittest

from tests.support.env_gate import env_gated


class EnvGateReportingTests(unittest.TestCase):
    def test_false_condition_is_reported_as_skipped(self) -> None:
        class Base(unittest.TestCase):
            def test_gated(self):
                self.fail("gated test must not run")

            def test_enabled(self):
                self.assertTrue(True)

        # Apply the decorator dynamically so this meta-test itself is not
        # classified as an environment-gated test in the suite manifest.
        gated = env_gated(False, "PostgreSQL DSN not configured")(Base.test_gated)
        suite_class = type(
            "Gated", (unittest.TestCase,),
            {"test_gated": gated, "test_enabled": Base.test_enabled},
        )
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(suite_class)
        result = unittest.TestResult()
        suite.run(result)
        self.assertEqual(result.testsRun, 2)
        self.assertEqual(len(result.skipped), 1)
        self.assertEqual(result.skipped[0][1], "PostgreSQL DSN not configured")
        self.assertEqual(len(result.failures), 0)
        self.assertEqual(len(result.errors), 0)


if __name__ == "__main__":
    unittest.main()
