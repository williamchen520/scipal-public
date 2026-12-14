"""CVE-2024-4367: viewer must disable pdf.js eval and scripting."""

import unittest
from pathlib import Path


class PdfJsEvalTests(unittest.TestCase):
    def test_viewer_disables_eval_and_scripting(self) -> None:
        text = Path("frontend/viewer.html").read_text(encoding="utf-8")
        self.assertIn("isEvalSupported: false", text)
        self.assertIn("enableScripting: false", text)


if __name__ == "__main__":
    unittest.main()
