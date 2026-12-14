"""S-01 rule ledger schema tests."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "docs/architecture/rule-ledger.json"


class RuleLedgerTests(unittest.TestCase):
    def test_entries_are_unique_and_complete(self) -> None:
        data = json.loads(LEDGER.read_text(encoding="utf-8"))
        rules = data["rules"]
        self.assertGreaterEqual(len(rules), 18)
        ids = [rule["rule_id"] for rule in rules]
        self.assertEqual(len(ids), len(set(ids)))
        for rule in rules:
            for key in ("rule_id", "origin", "scope", "last_saved", "never_retire"):
                self.assertIn(key, rule)

    def test_core_rules_never_retire(self) -> None:
        data = json.loads(LEDGER.read_text(encoding="utf-8"))
        rules = {rule["rule_id"]: rule for rule in data["rules"]}
        for rule_id in ("rule.0.arch-readonly", "rule.0a.arch-review", "rule.2.human-approval", "rule.12.no-red-merge"):
            self.assertTrue(rules[rule_id]["never_retire"])


if __name__ == "__main__":
    unittest.main()
