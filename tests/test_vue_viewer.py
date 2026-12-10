"""P0: Vue 3 viewer uses pdf.js 4.x ESM and cleans up."""

import unittest
from pathlib import Path


class VueViewerTest(unittest.TestCase):
    def test_vue_viewer_uses_pdfjs_4_esm(self) -> None:
        text = Path("frontend/viewer-vue.html").read_text(encoding="utf-8")
        self.assertIn("/vendor/vue.esm-browser.prod.js", text)
        self.assertIn("/vendor/pdf.min.mjs", text)
        self.assertIn("isEvalSupported: false", text)
        self.assertIn("enableScripting: false", text)
        self.assertIn("onBeforeUnmount", text)
        self.assertIn("loadingTask.destroy", text)

    def test_legacy_umd_not_used_by_vue_viewer(self) -> None:
        text = Path("frontend/viewer-vue.html").read_text(encoding="utf-8")
        self.assertNotIn("pdf.min.js", text)


if __name__ == "__main__":
    unittest.main()
