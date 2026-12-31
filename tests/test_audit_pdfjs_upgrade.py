"""P1-08 regression tests: legacy PDF.js UMD files removed in favour of 4.x ESM."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


class PdfJsUpgradeTests(unittest.TestCase):
    def test_legacy_vendor_bundle_is_gone(self) -> None:
        self.assertFalse(Path("frontend/vendor/pdf.min.js").exists())
        self.assertFalse(Path("frontend/vendor/pdf.worker.min.js").exists())

    def test_legacy_viewer_uses_esm_and_keeps_mitigations(self) -> None:
        text = Path("frontend/viewer.html").read_text(encoding="utf-8")
        self.assertIn("/vendor/pdf.min.mjs", text)
        self.assertIn("/vendor/pdf.worker.min.mjs", text)
        self.assertIn("isEvalSupported: false", text)
        self.assertIn("enableScripting: false", text)
        self.assertNotIn("pdf.min.js", text)

    def test_vendor_manifest_does_not_list_removed_bundles(self) -> None:
        assets = json.loads(
            Path("frontend/vendor/vendor-manifest.json").read_text(encoding="utf-8")
        )["assets"]
        names = {item["name"] for item in assets}
        self.assertNotIn("pdf.min.js", names)
        self.assertNotIn("pdf.worker.min.js", names)
        self.assertIn("pdf.min.mjs", names)
        self.assertIn("pdf.worker.min.mjs", names)
        for item in assets:
            self.assertRegex(item.get("sha256", ""), r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
