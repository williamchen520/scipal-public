"""P2-05/P2-06 regression tests: licenses, notice files and citation metadata."""

from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from scripts import build_project_release


class ReleaseMetadataTests(unittest.TestCase):
    def test_release_package_lists_real_third_party_notice_file(self) -> None:
        self.assertIn("THIRD_PARTY_LICENSES.md", build_project_release.ALLOWED_FILES)
        self.assertNotIn("THIRD_PARTY_NOTICES.md", build_project_release.ALLOWED_FILES)
        self.assertTrue(Path("THIRD_PARTY_LICENSES.md").is_file())

    def test_copyright_placeholders_are_replaced(self) -> None:
        for name in ("LICENSE", "NOTICE"):
            text = Path(name).read_text(encoding="utf-8")
            self.assertNotIn("<MAINTAINER>", text)
            self.assertIn("Wei Chen", text)

    def test_citation_points_to_public_gitee_repository(self) -> None:
        text = Path("CITATION.cff").read_text(encoding="utf-8")
        self.assertIn(
            'repository-code: "https://gitee.com/williamsucas/sci-pal-public"',
            text,
        )
        self.assertNotIn("https://github.com/williamchen520/sci-pal", text)

    def test_third_party_assets_cover_esm_pdf_and_vue(self) -> None:
        text = Path("THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        for name in (
            "pdf.min.mjs",
            "pdf.worker.min.mjs",
            "purify.min.js",
            "vue.esm-browser.prod.js",
        ):
            self.assertIn(name, text)

    def test_notice_matches_current_vendor_assets(self) -> None:
        text = Path("NOTICE").read_text(encoding="utf-8")
        for name in (
            "pdf.min.mjs",
            "pdf.worker.min.mjs",
            "purify.min.js",
            "vue.esm-browser.prod.js",
        ):
            self.assertIn(name, text)
        self.assertNotIn("pdf.min.js", text)
        self.assertNotIn("3.11.174", text)

    def test_third_party_inventory_lists_fixture_snapshots(self) -> None:
        text = Path("THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        for name in (
            "anndata-0.13.5", "dplyr-1.1.4", "limma-4.1.5",
            "nf-core-scrnaseq-4.2.0", "packaging-26.3", "scanpy-1.12.5",
        ):
            self.assertIn(name, text)

    def test_citation_does_not_bind_v33_97_to_old_release_doi(self) -> None:
        text = Path("CITATION.cff").read_text(encoding="utf-8")
        self.assertNotIn('doi: "10.5281/zenodo.25687510"', text)
        self.assertNotIn('url: "https://doi.org/10.5281/zenodo.25687510"', text)
        self.assertIn('doi: 10.5281/zenodo.25833916', text)
        self.assertIn("date-released: 2026-12-31", text)

    def test_release_scan_flags_generic_hex_key(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            path = Path(tmp) / "config.txt"
            path.write_text(
                "API_KEY=0123456789abcdef0123456789abcdef0123\n",
                encoding="utf-8",
            )
            self.assertTrue(build_project_release.scan(path, "config.txt"))

    def test_fixture_snapshots_have_license_files(self) -> None:
        base = Path("tests/fixtures/code_materialization/snapshots")
        for name in ("limma-4.1.5", "nf-core-scrnaseq-4.2.0"):
            self.assertTrue((base / name / "LICENSE").is_file(), name)

    def test_dsh_reference_snapshot_has_license_and_source(self) -> None:
        base = Path("docs/DSH官方参考")
        self.assertTrue((base / "LICENSE").is_file())
        self.assertTrue((base / "SOURCE.md").is_file())


if __name__ == "__main__":
    unittest.main()
