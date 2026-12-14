"""C-02 golden replay tests."""

from __future__ import annotations

import unittest

from scripts.replay_golden import diff, normalize


class GoldenDiffTests(unittest.TestCase):
    def test_volatile_fields_ignored(self) -> None:
        expected = normalize({"a": 1, "duration_ms": 10, "nested": {"request_id": "x"}})
        actual = normalize({"a": 1, "duration_ms": 99, "nested": {"request_id": "y"}})
        self.assertEqual(diff(expected, actual), [])

    def test_missing_and_changed_fields_reported(self) -> None:
        errors = diff({"a": 1, "b": 2}, {"a": 1})
        self.assertTrue(any("b: missing" in error for error in errors))

    def test_type_change_reported(self) -> None:
        self.assertTrue(diff({"a": 1}, {"a": "1"}))


if __name__ == "__main__":
    unittest.main()
