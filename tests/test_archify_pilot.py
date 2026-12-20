"""Archify pilot config and summary tests."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.check_archify import ARCHIFY_COMMIT, pilot_exit_code, summarize
from scripts.check_import_boundaries import RULES


class ArchifyPilotTest(unittest.TestCase):
    def test_config_matches_scipal_boundary_rules(self):
        config = json.loads(
            Path("config/archify.config.json").read_text(encoding="utf-8")
        )
        self.assertTrue(ARCHIFY_COMMIT)
        rules = {
            item["from"]: set(item.get("disallow") or [])
            for item in config["boundaries"]["rules"]
        }
        for source, forbidden in RULES.items():
            self.assertIn(source, config["boundaries"]["layers"])
            self.assertEqual(rules[source], forbidden)

    def test_summary_extracts_boundary_findings(self):
        result = summarize({
            "analysis": {"configDigest": "sha256:cfg", "coverage": {"files": 3}},
            "rules": ["architecture/boundary"],
            "summary": {"errors": 2, "warnings": 3},
            "diagnostics": [
                {"id": "ARCH-1", "code": "architecture/boundary"},
                {"id": "COUP-1", "code": "coupling/cycle"},
            ],
        })
        self.assertEqual(result["boundary_findings"], 1)
        self.assertEqual(result["boundary_ids"], ["ARCH-1"])
        self.assertEqual(result["summary"]["errors"], 2)
        self.assertEqual(result["analysis"]["configDigest"], "sha256:cfg")
        self.assertEqual(result["rules"], ["architecture/boundary"])

    def test_boundary_findings_fail_even_when_warning_gate_passes(self):
        self.assertEqual(pilot_exit_code(0, {
            "boundary_findings": 1, "parity_ok": True,
        }), 1)
        self.assertEqual(pilot_exit_code(0, {
            "boundary_findings": 0, "parity_ok": False,
        }), 1)
        self.assertEqual(pilot_exit_code(0, {
            "boundary_findings": 0, "parity_ok": True,
        }), 0)


if __name__ == "__main__":
    unittest.main()
