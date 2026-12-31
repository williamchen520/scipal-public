"""NS-03: generated artifact/counter sync helpers."""

from __future__ import annotations

import unittest

from scripts.sync_generated import _doc_errors, _update_text


class SyncGeneratedTextTests(unittest.TestCase):
    def test_update_text_rewrites_live_counters(self) -> None:
        text = (
            "3337 unit/integration tests (0 skipped)\n"
            "3337 tests, OK (skipped=0)\n"
            "code budget 130085 / warning 140000 / limit 160000\n"
        )
        updated = _update_text(text, 3400, 130100, audit=True)
        self.assertIn("3400 unit/integration tests (0 skipped)", updated)
        self.assertIn("3400 tests, OK (skipped=0)", updated)
        self.assertIn("code budget 130100 / warning", updated)

    def test_doc_errors_detects_stale_and_missing_counters(self) -> None:
        good = (
            "3400 unit/integration tests (0 skipped)\n"
            "3400 tests, OK (skipped=0)\n"
            "code budget 130100 / warning 140000 / limit 160000\n"
        )
        self.assertEqual(_doc_errors(good, 3400, 130100, audit=True), [])
        errors = _doc_errors(good, 3401, 130101, audit=True)
        self.assertTrue(any("test counter" in item for item in errors))
        self.assertTrue(any("tests, OK counter" in item for item in errors))
        self.assertTrue(any("code budget" in item for item in errors))
        self.assertTrue(_doc_errors("no counters here", 3400, 130100))


if __name__ == "__main__":
    unittest.main()
