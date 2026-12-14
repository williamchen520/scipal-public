"""C-05 drill plan tests."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.drill_plan import validate

ROOT = Path(__file__).resolve().parent.parent


class DrillPlanTests(unittest.TestCase):
    def test_plan_is_valid(self) -> None:
        plan = json.loads((ROOT / "docs/incidents/mutation-drill.json").read_text(encoding="utf-8"))
        self.assertEqual(validate(plan), [])
        self.assertGreaterEqual(len(plan["scenarios"]), 4)

    def test_unknown_layer_rejected(self) -> None:
        plan = {
            "schema_version": 1,
            "scenarios": [
                {"id": f"s{i}", "mutation": "x", "target": "t", "expected_layers": ["bogus"], "abort_if": "x"}
                for i in range(4)
            ],
        }
        self.assertTrue(any("unknown layer" in error for error in validate(plan)))


if __name__ == "__main__":
    unittest.main()
