"""S-04 docs inventory tests."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from scripts.docs_inventory import build


class DocsInventoryTests(unittest.TestCase):
    def test_counts_match_files(self) -> None:
        model = build()
        self.assertEqual(model["total"], len(model["files"]))
        self.assertEqual(model["total"], sum(model["counts"].values()))
        self.assertGreater(model["counts"]["process"], 0)

    def test_manifest_exists(self) -> None:
        path = Path(__file__).resolve().parent.parent / "docs/archive-manifest.md"
        self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
