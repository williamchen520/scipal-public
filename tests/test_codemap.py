"""Codemap freshness and module coverage."""
from __future__ import annotations

import unittest

from scripts.export_codemap import MODULES, OUT, ROOT, render


class CodemapTest(unittest.TestCase):
    def test_codemap_is_current(self):
        self.assertTrue(OUT.exists())
        self.assertEqual(OUT.read_text(encoding="utf-8"), render())

    def test_module_paths_exist(self):
        for _lane, path, *_rest in MODULES:
            self.assertTrue((ROOT / path).exists(), path)

    def test_five_lanes_present(self):
        text = render()
        for lane in ("human", "orchestration", "domain", "data", "execution"):
            self.assertIn(f"`{lane}`", text)

    def test_forbidden_arbitration_dependency(self):
        text = render()
        self.assertIn("services/arbitration", text)
        self.assertIn("services/agents", text)


if __name__ == "__main__":
    unittest.main()
