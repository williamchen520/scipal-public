"""Flaky report tests."""

from __future__ import annotations

import unittest

from scripts.flaky_report import flaky_candidates
from scripts.run_tests import _parse_verbose

OUTPUT = """test_a (tests.test_x.Case.test_a) ... ok
test_b (tests.test_x.Case.test_b) ... FAIL
test_c (tests.test_x.Case.test_c) ... skipped 'slow'
"""


class FlakyTests(unittest.TestCase):
    def test_parse_verbose(self) -> None:
        self.assertEqual(
            _parse_verbose(OUTPUT),
            [
                {"id": "tests.test_x.Case.test_a", "status": "pass"},
                {"id": "tests.test_x.Case.test_b", "status": "fail"},
                {"id": "tests.test_x.Case.test_c", "status": "skip"},
            ],
        )

    def test_three_flips(self) -> None:
        history = [
            {"tests": [{"id": "t", "status": "pass"}]},
            {"tests": [{"id": "t", "status": "fail"}]},
            {"tests": [{"id": "t", "status": "pass"}]},
        ]
        self.assertEqual(flaky_candidates(history), [{"id": "t", "recent": ["pass", "fail", "pass"]}])

    def test_stable_not_flagged(self) -> None:
        history = [{"tests": [{"id": "t", "status": "pass"}]} for _ in range(3)]
        self.assertEqual(flaky_candidates(history), [])


if __name__ == "__main__":
    unittest.main()
