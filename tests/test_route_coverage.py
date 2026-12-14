"""DOC-05: route coverage gate is wired and above threshold."""

import unittest

from scripts.check_route_coverage import coverage


class RouteCoverageTest(unittest.TestCase):
    def test_coverage_above_gate(self) -> None:
        covered, missing = coverage()
        total = len(covered) + len(missing)
        self.assertGreaterEqual(len(covered) / total, 0.90)

    def test_known_route_is_covered(self) -> None:
        covered, _ = coverage()
        self.assertIn("/api/qa/ask", covered)


if __name__ == "__main__":
    unittest.main()
