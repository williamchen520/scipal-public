"""PDF and web extraction for the independent docs RAG."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from docs_rag.extract import (
    extract_html,
    extract_pdf_bytes,
    fetch_url,
    summary_from_text,
)
from docs_rag.ingest import doc_files


class DocsExtractTest(unittest.TestCase):
    def test_html_extraction_skips_scripts_and_keeps_headings(self):
        title, text = extract_html(
            "<html><head><title>Guide</title><style>p{color:red}</style></head>"
            "<body><h1>Install</h1><p>Run the command.</p>"
            "<script>alert(1)</script></body></html>"
        )
        self.assertEqual(title, "Guide")
        self.assertIn("# Install", text)
        self.assertIn("Run the command.", text)
        self.assertNotIn("alert", text)
        self.assertNotIn("color:red", text)

    def test_pdf_extraction_reads_all_pages(self):
        page = mock.MagicMock()
        page.extract_text.return_value = "PDF text"
        reader = mock.MagicMock()
        reader.pages = [page, page]
        with mock.patch("docs_rag.extract.PdfReader", return_value=reader):
            text = extract_pdf_bytes(b"%PDF-1.4")
        self.assertIn("PDF text", text)
        self.assertEqual(text.count("PDF text"), 2)

    def test_fetch_url_extracts_html_and_title(self):
        response = mock.MagicMock()
        response.headers = {"content-type": "text/html; charset=utf-8"}
        response.text = "<html><head><title>Manual</title></head><body><h1>API</h1></body></html>"
        with mock.patch("requests.get", return_value=response) as get:
            title, text = fetch_url("https://example.org/manual")
        self.assertEqual(title, "Manual")
        self.assertIn("# API", text)
        get.assert_called_once()

    def test_summary_uses_first_body_line(self):
        title, summary = summary_from_text("# Heading\n\nThe first body line.", "fallback")
        self.assertEqual(title, "fallback")
        self.assertEqual(summary, "The first body line.")

    def test_doc_files_supports_markdown_pdf_and_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("a.md", "b.pdf", "c.html", "d.txt"):
                (root / name).write_text("x", encoding="utf-8")
            found = {path.name for path in doc_files(root)}
        self.assertEqual(found, {"a.md", "b.pdf", "c.html"})


if __name__ == "__main__":
    unittest.main()
