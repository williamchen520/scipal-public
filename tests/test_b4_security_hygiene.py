"""B4 batch 1: headers, health, safe comparisons, watch SQL fields, fetch_html."""

from __future__ import annotations

import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from flask import Flask, jsonify

from api_server_factory import _install_security_headers
from services.h5_webhook import verify as verify_h5
from services.imports import html_access
from services.online import ingest
from services.security.compare import safe_equals
from services.watch import pg_writes


class _Response:
    def __init__(self, status=200, body=b"<html>ok</html>"):
        self.status = status
        self.headers = {"Content-Type": "text/html"}
        self._body = body
        self._offset = 0
        self.closed = False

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


class SafeCompareTests(unittest.TestCase):
    def test_unicode_and_empty_tokens_never_raise(self) -> None:
        self.assertTrue(safe_equals("ascii-token", "ascii-token"))
        self.assertTrue(safe_equals("密钥🔒", "密钥🔒"))
        self.assertFalse(safe_equals("密钥🔒", "ascii"))
        self.assertFalse(safe_equals("", ""))
        self.assertFalse(safe_equals(None, "x"))

    def test_unicode_webhook_signature_is_rejected_not_500(self) -> None:
        ok, reason = verify_h5(
            b"{}", str(int(time.time())), "签名😀", "secret"
        )
        self.assertFalse(ok)
        self.assertEqual(reason, "signature mismatch")


class SecurityHeadersTests(unittest.TestCase):
    def test_baseline_headers_and_https_hsts(self) -> None:
        app = Flask(__name__)
        _install_security_headers(app)

        @app.get("/ok")
        def ok():
            return jsonify({"ok": True})

        client = app.test_client()
        response = client.get("/ok")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
        self.assertNotIn("Strict-Transport-Security", response.headers)
        secure = client.get("/ok", base_url="https://localhost")
        self.assertIn("Strict-Transport-Security", secure.headers)
        caddy = Path("deploy/Caddyfile").read_text(encoding="utf-8")
        for header in ("X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy"):
            self.assertIn(header, caddy)


class FetchHtmlSafetyTests(unittest.TestCase):
    def test_private_url_is_rejected_before_network(self) -> None:
        with mock.patch("utils.safe_url.socket.create_connection") as connect:
            with self.assertRaises(ingest.IngestError):
                html_access.fetch_html("http://127.0.0.1/private")
        connect.assert_not_called()

    def test_public_html_is_fetched_through_safe_fetch(self) -> None:
        response = _Response()

        @contextmanager
        def fake_open(url, **kwargs):
            try:
                yield response
            finally:
                response.close()

        with mock.patch.object(ingest, "open_public_url", side_effect=fake_open) as opener:
            text = html_access.fetch_html(
                "https://public.example/article", timeout=120
            )
        self.assertEqual(text, "<html>ok</html>")
        kwargs = opener.call_args.kwargs
        self.assertTrue(kwargs["follow_redirects"])
        self.assertEqual(kwargs["timeout"], 30.0)
        self.assertTrue(response.closed)


class WatchSqlWhitelistTests(unittest.TestCase):
    def test_unknown_update_fields_are_rejected(self) -> None:
        for fn in (pg_writes.update_profile, pg_writes.update_run, pg_writes.update_item):
            with self.subTest(fn=fn.__name__), self.assertRaises(pg_writes.WatchWriteError):
                fn(1, {"name); SELECT 1; --": "x"})

    def test_allowed_fields_remain_parameterized(self) -> None:
        class Conn:
            def __init__(self):
                self.calls = []

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def execute(self, sql, params=None):
                self.calls.append((sql, params))
                return self

            def fetchone(self):
                return {"id": 1}

        conn = Conn()
        with mock.patch.object(pg_writes, "_pg", return_value=conn):
            pg_writes.update_profile(1, {"name": "new%name"})
        sql, params = conn.calls[0]
        self.assertIn("name = %s", sql)
        self.assertEqual(params, ["new%name", 1])


if __name__ == "__main__":
    unittest.main()
