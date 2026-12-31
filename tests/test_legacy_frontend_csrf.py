"""Legacy frontend pages must load the shared CSRF fetch wrapper early."""

from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
HELPER_TAG = '<script src="/src/csrf.js"></script>'


class LegacyFrontendCsrfTests(unittest.TestCase):
    def test_all_legacy_pages_load_helper_before_other_scripts(self) -> None:
        pages = sorted(FRONTEND.glob("*.html"))
        self.assertTrue(pages)
        for page in pages:
            with self.subTest(page=page.name):
                text = page.read_text(encoding="utf-8")
                self.assertIn(HELPER_TAG, text)
                helper_at = text.index(HELPER_TAG)
                others = [
                    match.start()
                    for match in re.finditer(r"<script\b", text)
                    if match.start() != helper_at
                ]
                self.assertLess(helper_at, min(others, default=len(text)))

    def test_helper_adds_header_only_for_same_origin_unsafe_methods(self) -> None:
        text = (FRONTEND / "src" / "csrf.js").read_text(encoding="utf-8")
        self.assertIn('const prefix = "scipal_csrf=";', text)
        self.assertIn('headers.set("X-CSRF-Token", token);', text)
        self.assertIn('safeMethods = new Set(["GET", "HEAD", "OPTIONS"])', text)
        self.assertIn("origin === window.location.origin", text)


if __name__ == "__main__":
    unittest.main()
