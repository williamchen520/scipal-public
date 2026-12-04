"""Golden snapshot file validation."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class GoldenSnapshotTests(unittest.TestCase):
    def test_snapshots_are_well_formed(self) -> None:
        paths = sorted((ROOT / "eval/golden").glob("*.json"))
        self.assertTrue(paths)
        for path in paths:
            snapshot = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("name", snapshot)
            self.assertIn("request", snapshot)
            self.assertIn("status", snapshot)
            self.assertIn("response", snapshot)
            self.assertTrue(snapshot["request"]["path"].startswith("/"))


if __name__ == "__main__":
    unittest.main()
