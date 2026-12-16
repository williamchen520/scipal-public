"""Tests for the independent code-rag HTTP service."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from code_rag.api import create_app


class CodeRagApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = create_app().test_client()

    def test_internal_token_required_when_configured(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_INTERNAL_TOKEN": "t"}):
            with mock.patch("code_rag.api.health", return_value={"ok": True}):
                self.assertEqual(self.client.get("/health").status_code, 401)
                self.assertEqual(
                    self.client.get(
                        "/health", headers={"X-SCIPAL-Internal-Token": "t"}
                    ).status_code,
                    200,
                )

    def test_health(self) -> None:
        with mock.patch("code_rag.api.health", return_value={"ok": True, "units": 1}):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])

    def test_health_reports_write_dsn_configuration(self) -> None:
        env = {
            "SCIPAL_CODE_READ_DSN": "read-dsn",
            "SCIPAL_CODE_WRITE_DSN": "",
            "SCIPAL_CODE_DSN": "",
            "SCIPAL_CODE_ALLOW_READER_WRITE": "",
            "SCIPAL_INTERNAL_TOKEN": "",
        }
        with mock.patch.dict(os.environ, env):
            with mock.patch("code_rag.api.health", return_value={"ok": True}):
                missing = self.client.get("/health").get_json()
        self.assertFalse(missing["write_dsn_configured"])
        self.assertEqual(missing["write_dsn_source"], "missing")
        with mock.patch.dict(os.environ, {**env, "SCIPAL_CODE_ALLOW_READER_WRITE": "1"}):
            with mock.patch("code_rag.api.health", return_value={"ok": True}):
                fallback = self.client.get("/health").get_json()
        self.assertTrue(fallback["write_dsn_configured"])
        self.assertEqual(fallback["write_dsn_source"], "read_fallback")

    def test_search_rejects_empty_query(self) -> None:
        response = self.client.post("/libraries/lib_1/search", json={"query": ""})
        self.assertEqual(response.status_code, 400)

    def test_search_returns_hits(self) -> None:
        with mock.patch.dict(os.environ, {
            "SCIPAL_CODE_WRITE_DSN": "write-dsn",
            "SCIPAL_INTERNAL_TOKEN": "",
        }):
            with mock.patch("code_rag.api._search", return_value=[{"symbol_name": "f"}]), \
                 mock.patch("code_rag.api.record_event", return_value="evt"):
                response = self.client.post("/libraries/lib_1/search", json={"query": "f"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["hits"][0]["symbol_name"], "f")

    def test_search_requires_write_dsn(self) -> None:
        with mock.patch.dict(os.environ, {
            "SCIPAL_CODE_READ_DSN": "read-dsn",
            "SCIPAL_CODE_WRITE_DSN": "",
            "SCIPAL_CODE_DSN": "",
            "SCIPAL_CODE_ALLOW_READER_WRITE": "",
            "SCIPAL_INTERNAL_TOKEN": "",
        }):
            response = self.client.post("/libraries/lib_1/search", json={"query": "f"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "code_write_dsn_not_configured")

    def test_trace_requires_unit(self) -> None:
        response = self.client.get("/libraries/lib_1/trace")
        self.assertEqual(response.status_code, 400)

    def test_feedback_uses_write_dsn(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "SCIPAL_CODE_READ_DSN": "read-dsn",
                "SCIPAL_CODE_WRITE_DSN": "write-dsn",
                "SCIPAL_INTERNAL_TOKEN": "",
            },
        ):
            with mock.patch(
                "code_rag.api.record_feedback", return_value=(True, "")
            ) as record:
                response = self.client.post(
                    "/libraries/lib_1/feedback",
                    json={"event_id": "e1", "verdict": "good"},
                )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(record.call_args.kwargs["dsn"], "write-dsn")

    def test_search_records_event_with_write_dsn(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "SCIPAL_CODE_READ_DSN": "read-dsn",
                "SCIPAL_CODE_WRITE_DSN": "write-dsn",
                "SCIPAL_INTERNAL_TOKEN": "",
            },
        ):
            with mock.patch("code_rag.api._search", return_value=[]):
                connection = mock.MagicMock()
                connection.__enter__.return_value = connection
                connection.__exit__.return_value = False
                connection.execute.return_value.fetchone.return_value = None
                with mock.patch("code_rag.api.connection", return_value=connection):
                    with mock.patch(
                        "code_rag.api.record_event", return_value="evt"
                    ) as record:
                        response = self.client.post(
                            "/libraries/lib_1/search",
                            json={"query": "normalize"},
                        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(record.call_args.kwargs["dsn"], "write-dsn")


if __name__ == "__main__":
    unittest.main()
