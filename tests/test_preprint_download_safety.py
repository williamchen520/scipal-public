"""M-19: preprint/watch OA PDF downloads must resist SSRF and redirects."""

from __future__ import annotations

import os
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from services.online import ingest
from services.search import preprint_sources


class _FakeResponse:
    def __init__(self, status=200, headers=None, body=b""):
        self.status = status
        self.headers = headers or {}
        self._body = body
        self._offset = 0
        self.closed = False

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")

    def read(self, size=-1):
        if size is None or size < 0:
            size = len(self._body) - self._offset
        chunk = self._body[self._offset:self._offset + size]
        self._offset += len(chunk)
        return chunk

    def getheader(self, name, default=""):
        return self.headers.get(name, default)

    def close(self):
        self.closed = True


class PreprintDownloadSafetyTests(unittest.TestCase):
    def test_private_loopback_and_file_urls_are_rejected_before_network(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "x.pdf"
            for url in (
                "file:///etc/passwd",
                "http://127.0.0.1/x.pdf",
                "http://10.0.0.5/x.pdf",
                "http://169.254.169.254/latest/meta-data/",
                "http://[::1]/x.pdf",
                "http://224.0.0.1/x.pdf",
                "http://0.0.0.0/x.pdf",
            ):
                with self.subTest(url=url), mock.patch(
                    "utils.safe_url.socket.create_connection"
                ) as connect:
                    with self.assertRaises(ingest.IngestError):
                        preprint_sources.download_pdf(url, target)
                connect.assert_not_called()

    def test_download_uses_public_redirect_helper(self) -> None:
        captured = {}

        @contextmanager
        def fake_open(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            response = _FakeResponse(
                headers={"Content-Type": "application/pdf"}, body=b"%PDF-1.7",
            )
            try:
                yield response
            finally:
                response.close()

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            ingest, "open_public_url", side_effect=fake_open
        ):
            target = preprint_sources.download_pdf(
                "https://public.example/paper.pdf", Path(tmp) / "x.pdf",
            )
            self.assertEqual(target.read_bytes(), b"%PDF-1.7")
        self.assertEqual(captured["url"], "https://public.example/paper.pdf")
        self.assertTrue(captured["follow_redirects"])
        self.assertEqual(captured["max_redirects"], 5)

    def test_response_size_limit_is_enforced(self) -> None:
        response = _FakeResponse(body=b"x" * 11)

        @contextmanager
        def fake_open(url, **kwargs):
            try:
                yield response
            finally:
                response.close()

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            ingest, "MAX_BYTES", 10
        ), mock.patch.object(
            ingest, "open_public_url", side_effect=fake_open
        ):
            target = Path(tmp) / "x.pdf"
            with self.assertRaises(ingest.IngestError):
                preprint_sources.download_pdf("https://public.example/x.pdf", target)
            self.assertFalse(target.exists())
        self.assertTrue(response.closed)

    def test_success_caps_timeout_and_uses_helper(self) -> None:
        response = _FakeResponse(
            headers={"Content-Type": "application/pdf"}, body=b"%PDF-1.7"
        )

        @contextmanager
        def fake_open(url, **kwargs):
            try:
                yield response
            finally:
                response.close()

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            ingest, "open_public_url", side_effect=fake_open
        ) as opener:
            target = preprint_sources.download_pdf(
                "https://public.example/x.pdf", Path(tmp) / "x.pdf", timeout=120
            )
            self.assertEqual(target.read_bytes(), b"%PDF-1.7")
        kwargs = opener.call_args.kwargs
        self.assertTrue(kwargs["follow_redirects"])
        self.assertEqual(kwargs["timeout"], 30.0)
        self.assertTrue(response.closed)

    def test_safe_url_accepts_public_dns_and_rejects_resolution_failure(self) -> None:
        public = [(2, 1, 6, "", ("93.184.216.34", 0))]
        with mock.patch(
            "utils.safe_url.socket.getaddrinfo", return_value=public
        ):
            self.assertEqual(
                ingest._safe_url("https://example.org/x.pdf"),
                "https://example.org/x.pdf",
            )
        with mock.patch(
            "utils.safe_url.socket.getaddrinfo",
            side_effect=OSError("dns down"),
        ):
            with self.assertRaises(ingest.IngestError):
                ingest._safe_url("https://example.org/x.pdf")


if __name__ == "__main__":
    unittest.main()
