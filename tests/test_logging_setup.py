"""5A-1 logging choke point tests."""

from __future__ import annotations

import logging
import unittest

from flask import Flask

from services.observability.logging_setup import (
    RedactionFilter,
    configure_logging,
    init_request_context,
    redact,
)


class RedactionTests(unittest.TestCase):
    def test_redacts_tokens_dsn_and_email(self) -> None:
        text = 'Authorization: Bearer abc123 token=secret NCBI_API_KEY="760xyz" user@example.com postgresql://u:p@host/db'
        out = redact(text)
        self.assertNotIn("abc123", out)
        self.assertNotIn("760xyz", out)
        self.assertNotIn("user@example.com", out)
        self.assertNotIn("postgresql://u:p@host/db", out)
        self.assertIn("***", out)

    def test_filter_rewrites_record(self) -> None:
        record = logging.LogRecord("x", logging.INFO, __file__, 1, "token=%s", ("abc",), None)
        RedactionFilter().filter(record)
        self.assertNotIn("abc", record.getMessage())

    def test_configure_is_idempotent(self) -> None:
        configure_logging("INFO")
        first = list(logging.getLogger().handlers)
        configure_logging("INFO")
        self.assertEqual(first, logging.getLogger().handlers)


class RequestIdTests(unittest.TestCase):
    def test_generates_and_propagates_request_id(self) -> None:
        app = Flask(__name__)
        init_request_context(app)

        @app.get("/ping")
        def ping():
            return "ok"

        client = app.test_client()
        echoed = client.get("/ping", headers={"X-Request-ID": "req_test"}).headers["X-Request-ID"]
        generated = client.get("/ping").headers["X-Request-ID"]
        self.assertEqual(echoed, "req_test")
        self.assertTrue(generated.startswith("req_"))


if __name__ == "__main__":
    unittest.main()
