"""8D: license inventory must exist and SPDX ids must agree."""

from __future__ import annotations

import json
import unittest
from pathlib import Path


class LicenseInventoryTest(unittest.TestCase):
    def test_notice_and_third_party_exist(self) -> None:
        self.assertTrue(Path("NOTICE").is_file())
        text = Path("THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        for name in ("PyMuPDF", "psycopg", "pdf.min.mjs", "csl_styles", "MinerU"):
            self.assertIn(name, text)

    def test_vendor_manifest_has_hashes(self) -> None:
        data = json.loads(Path("frontend/vendor/vendor-manifest.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(data["assets"]), 5)
        for item in data["assets"]:
            self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")

    def test_spdx_is_only(self) -> None:
        self.assertIn("AGPL-3.0-only", Path("CITATION.cff").read_text(encoding="utf-8"))
        self.assertNotIn("AGPL-3.0-or-later", Path("CITATION.cff").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
