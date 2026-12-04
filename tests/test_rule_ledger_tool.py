"""S-01 rule ledger tooling tests."""

from __future__ import annotations

import unittest

from scripts.rule_ledger import load, touch, validate

class RuleLedgerToolTests(unittest.TestCase):
    def test_ledger_valid(self) -> None:
        from pathlib import Path

        data = load(Path(__file__).resolve().parent.parent)
        self.assertEqual(validate(data), [])

    def test_touch_updates_date(self) -> None:
        data = {"rules": [{"rule_id": "x", "origin": "o", "scope": "s", "last_saved": None, "never_retire": False}]}
        touch(data, "x", "2026-12-04", "test")
        self.assertEqual(data["rules"][0]["last_saved"], "2026-12-04")
        self.assertEqual(data["rules"][0]["last_saved_reason"], "test")


if __name__ == "__main__":
    unittest.main()
