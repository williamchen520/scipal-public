"""Batch sources, preprint ingest, metadata backfill, JATS figure fallback."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.search import preprint_ingest

class PreprintIngestTests(unittest.TestCase):
    def test_ingest_pdf_no_parse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(
                preprint_ingest, "download_pdf", return_value=Path(tmp) / "a.pdf"
            ) as downloader:
                result = preprint_ingest.ingest_pdf(
                    "https://x/a.pdf", "a.pdf", {"title": "T"},
                    documents_dir=tmp, db_path=Path(tmp) / "t.db", parse=False,
                )
            self.assertFalse(result["parsed"])
            downloader.assert_called_once()

    def test_ingest_pdf_parse_calls_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(preprint_ingest, "download_pdf"), mock.patch(
                "build_db.parse_service.parse_and_store",
                return_value={"paper_id": "p1", "title": "T", "paragraph_count": 3},
            ) as parser, mock.patch.object(preprint_ingest, "_patch_metadata") as patcher:
                result = preprint_ingest.ingest_pdf(
                    "https://x/a.pdf", "a.pdf", {"title": "T"},
                    documents_dir=tmp, db_path=Path(tmp) / "t.db", parse=True,
                )
            self.assertTrue(result["parsed"])
            parser.assert_called_once()
            patcher.assert_called_once()



if __name__ == "__main__":
    unittest.main()
