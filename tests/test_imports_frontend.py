"""P2.3 frontend import timeline contract."""

from __future__ import annotations

import unittest
from pathlib import Path


class ImportsFrontendTests(unittest.TestCase):
    def test_timeline_and_repair_hooks_exist(self) -> None:
        html = (Path(__file__).resolve().parents[1] / "frontend" / "imports.html").read_text(encoding="utf-8")
        self.assertIn("function renderSession", html)
        self.assertIn("stageText", html)
        self.assertIn("/metadata", html)
        self.assertIn("needs_review", html)
        self.assertIn("HISTORY_KEY", html)
        self.assertIn("pollDelay", html)
        self.assertIn("setTimeout(refresh, delay)", html)
        self.assertIn("validFiles", html)
        self.assertIn("validLibrary", html)
        self.assertIn("refreshBatch", html)
        self.assertIn("/api/ingest-tracking/batches/", html)


if __name__ == "__main__":
    unittest.main()
