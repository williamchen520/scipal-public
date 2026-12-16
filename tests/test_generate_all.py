"""P5: one generate command owns all generated artifacts."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.export_routes import manifest_matches
from scripts.generate_all import STEPS


class GenerateAllTest(unittest.TestCase):
    def test_step_order(self) -> None:
        labels = [label for label, _ in STEPS]
        self.assertEqual(labels, ["routes", "codemap", "code-map", "code-graph", "spec", "checklist"])

    def test_route_manifest_staleness_is_detected(self) -> None:
        rows = [{"rule": "/x", "method": "GET", "endpoint": "x.y", "blueprint": "x"}]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "routes.json"
            out.write_text(json.dumps({"count": len(rows), "routes": rows}), encoding="utf-8")
            self.assertTrue(manifest_matches(out, rows))
            self.assertFalse(manifest_matches(out, rows + [rows[0]]))

    def test_pre_commit_uses_generate_all(self) -> None:
        text = Path(".githooks/pre-commit").read_text(encoding="utf-8")
        self.assertIn("scripts/generate_all.py --check", text)


if __name__ == "__main__":
    unittest.main()
