"""D3 online ingest worker tests."""

from __future__ import annotations

import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from services.online import ingest


class OnlineIngestTests(unittest.TestCase):
    def test_safe_url_rejects_private_and_file(self) -> None:
        for value in ("file:///etc/passwd", "http://127.0.0.1/a", "http://localhost/a"):
            with self.assertRaises(ingest.IngestError):
                ingest._safe_url(value)

    def test_fetch_uses_public_redirect_helper(self) -> None:
        captured = {}

        class Response:
            status = 200
            headers = {"Content-Type": "text/html"}
            _offset = 0

            def read(self, size=-1):
                body = b"<html></html>"
                chunk = body[self._offset:self._offset + size]
                self._offset += len(chunk)
                return chunk

            def getheader(self, name, default=""):
                return self.headers.get(name, default)

        @contextmanager
        def fake_open(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            yield Response()

        with mock.patch.object(ingest, "open_public_url", side_effect=fake_open):
            data, content_type = ingest._fetch("https://public.example/paper")
        self.assertEqual(data, b"<html></html>")
        self.assertEqual(content_type, "text/html")
        self.assertEqual(captured["url"], "https://public.example/paper")
        self.assertTrue(captured["follow_redirects"])
        self.assertEqual(captured["max_redirects"], 5)

    def test_no_url_uses_abstract(self) -> None:
        with mock.patch.object(
            ingest.abstract_paper,
            "ensure_abstract_paper",
            return_value={"paper_id": "paper_abs"},
        ), mock.patch.object(
            ingest.candidates,
            "mark_status",
            return_value={"ingest_status": "draft"},
        ) as mark:
            result = ingest.ingest(
                {
                    "candidate_id": "c1",
                    "url": "",
                    "source": "pubmed",
                    "external_id": "PMID:1",
                }
            )
        self.assertEqual(result["ingest_status"], "draft")
        mark.assert_called_once()

    def test_html_success(self) -> None:
        candidate = {
            "candidate_id": "c1",
            "url": "https://example.org/a",
            "best_format": "html",
        }
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            ingest, "_staging_root", return_value=Path(tmp)
        ), mock.patch.object(ingest, "_fetch", return_value=(b"<html></html>", "text/html")), mock.patch.object(
            ingest, "create_import", return_value={"import_id": "imp_1"}
        ) as create, mock.patch.object(
            ingest,
            "process_import",
            return_value={
                "items": [
                    {"status": "built", "parsed_json": {"paper_id": "paper_1"}, "error": ""}
                ]
            },
        ), mock.patch.object(
            ingest.candidates, "mark_status", return_value={"ingest_status": "draft"}
        ) as mark:
            result = ingest.ingest(candidate)
        self.assertEqual(result["ingest_status"], "draft")
        self.assertEqual(create.call_args.kwargs["origin"], "online")
        mark.assert_called_once()

    def test_format_priority(self) -> None:
        self.assertEqual(
            ingest._format({"best_format": "pdf", "url": "https://x/a.html"}, "text/html"),
            "html",
        )


if __name__ == "__main__":
    unittest.main()
