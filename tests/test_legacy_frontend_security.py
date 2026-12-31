"""L-21: legacy pages must not persist manual tokens or inject unescaped text."""

from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


class LegacyFrontendSecurityTests(unittest.TestCase):
    def test_manual_human_token_is_not_persisted(self) -> None:
        for page in sorted(FRONTEND.glob("*.html")):
            with self.subTest(page=page.name):
                text = page.read_text(encoding="utf-8")
                self.assertNotIn("scipal-human-token", text)

    def test_trace_escapes_trace_metadata(self) -> None:
        text = (FRONTEND / "trace.html").read_text(encoding="utf-8")
        for value in (
            "esc(link.target_type)",
            "esc(label)",
            "esc(link.source)",
            "esc(link.confidence)",
        ):
            self.assertIn(value, text)

    def test_compare_and_viewer_escape_dynamic_text(self) -> None:
        compare = (FRONTEND / "compare.html").read_text(encoding="utf-8")
        self.assertIn("${esc(p.paper_id)}", compare)
        self.assertIn("${esc((p.year || '?')", compare)
        viewer = (FRONTEND / "viewer.html").read_text(encoding="utf-8")
        self.assertIn("${esc(e.message)}", viewer)


if __name__ == "__main__":
    unittest.main()
