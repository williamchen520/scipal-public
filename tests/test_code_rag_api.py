"""Tests for the independent code-rag HTTP service."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from code_rag.api import create_app
from code_rag.full_file import CodeFileError


class CodeRagApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._env = mock.patch.dict(
            os.environ,
            {
                "SCIPAL_INTERNAL_TOKEN": "test-token",
                "SCIPAL_CODE_WORKSPACE_REQUIRED": "0",
            },
            clear=False,
        )
        self._env.start()
        self.addCleanup(self._env.stop)
        self.client = create_app().test_client()
        self.client.environ_base["HTTP_X_SCIPAL_INTERNAL_TOKEN"] = "test-token"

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

    def test_missing_token_configuration_fails_closed(self) -> None:
        with mock.patch.dict(os.environ, {"SCIPAL_INTERNAL_TOKEN": ""}, clear=False):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["code"], "code_auth_not_configured")

    def test_health_reports_write_dsn_configuration(self) -> None:
        env = {
            "SCIPAL_CODE_READ_DSN": "read-dsn",
            "SCIPAL_CODE_WRITE_DSN": "",
            "SCIPAL_CODE_DSN": "",
            "SCIPAL_CODE_ALLOW_READER_WRITE": "",
            "SCIPAL_INTERNAL_TOKEN": "test-token",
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
            "SCIPAL_INTERNAL_TOKEN": "test-token",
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
            "SCIPAL_INTERNAL_TOKEN": "test-token",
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
            "SCIPAL_INTERNAL_TOKEN": "test-token",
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
                "SCIPAL_INTERNAL_TOKEN": "test-token",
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

    def test_full_file_route_reads_by_path(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_CODE_READ_DSN": "read-dsn", "SCIPAL_INTERNAL_TOKEN": "test-token"},
        ):
            with mock.patch(
                "code_rag.api.get_full_file",
                return_value={"kind": "code_full_file", "text": "source"},
            ) as read:
                response = self.client.get(
                    "/libraries/lib_1/file",
                    query_string={"path": "pkg/a.py", "snapshot_id": "snap_1"},
                )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["text"], "source")
        read.assert_called_once_with(
            "lib_1", "pkg/a.py", snapshot_id="snap_1", dsn="read-dsn"
        )

    def test_full_file_route_reads_by_unit(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_CODE_READ_DSN": "read-dsn", "SCIPAL_INTERNAL_TOKEN": "test-token"},
        ):
            with mock.patch(
                "code_rag.api.get_file_for_unit",
                return_value={"kind": "code_full_file", "text": "source"},
            ) as read:
                response = self.client.get(
                    "/libraries/lib_1/file",
                    query_string={"unit_id": "unit_1", "snapshot_id": "snap_1"},
                )
        self.assertEqual(response.status_code, 200)
        read.assert_called_once_with(
            "lib_1", "unit_1", snapshot_id="snap_1", dsn="read-dsn"
        )

    def test_full_file_route_requires_one_selector(self) -> None:
        missing = self.client.get("/libraries/lib_1/file")
        both = self.client.get(
            "/libraries/lib_1/file",
            query_string={"path": "pkg/a.py", "unit_id": "unit_1"},
        )
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(both.status_code, 400)

    def test_full_file_route_reports_integrity_failure(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_CODE_READ_DSN": "read-dsn", "SCIPAL_INTERNAL_TOKEN": "test-token"},
        ):
            with mock.patch(
                "code_rag.api.get_full_file",
                side_effect=CodeFileError(
                    "content_hash_mismatch", "full-file content hash mismatch"
                ),
            ):
                response = self.client.get(
                    "/libraries/lib_1/file",
                    query_string={"path": "pkg/a.py"},
                )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["code"], "content_hash_mismatch")

    def test_snapshot_route_reads_pinned_binding(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_CODE_READ_DSN": "read-dsn", "SCIPAL_INTERNAL_TOKEN": "test-token"},
        ):
            with mock.patch(
                "code_rag.api.get_snapshot",
                return_value={
                    "kind": "code_snapshot",
                    "snapshot_id": "snap_old",
                    "is_active": False,
                },
            ) as read:
                response = self.client.get(
                    "/libraries/lib_1/snapshot",
                    query_string={"snapshot_id": "snap_old"},
                )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["snapshot_id"], "snap_old")
        read.assert_called_once_with(
            "lib_1", snapshot_id="snap_old", dsn="read-dsn"
        )

    def test_search_enrichment_uses_each_hit_snapshot(self) -> None:
        hits = [
            {
                "unit_id": "u_old",
                "snapshot_id": "snap_old",
                "unit_type": "function",
                "symbol_name": "old",
                "path": "old.py",
                "start_line": 1,
                "end_line": 2,
                "score": 1.0,
            },
            {
                "unit_id": "u_new",
                "snapshot_id": "snap_new",
                "unit_type": "function",
                "symbol_name": "new",
                "path": "new.py",
                "start_line": 1,
                "end_line": 2,
                "score": 0.5,
            },
        ]
        connection = mock.MagicMock()
        connection.__enter__.return_value = connection
        connection.__exit__.return_value = False
        connection.execute.return_value.fetchall.return_value = [
            {
                "snapshot_id": "snap_old",
                "repo_url": "https://example.org/old",
                "license": "MIT",
                "source_type": "git",
                "archive_sha256": "",
                "sbom_json": {},
                "commit_sha": "old_sha",
                "ref": "v1",
                "package_version": "1.0",
                "environment_id": "env_old",
                "manager": "pip",
                "base_version": "1.0",
            },
            {
                "snapshot_id": "snap_new",
                "repo_url": "https://example.org/new",
                "license": "MIT",
                "source_type": "git",
                "archive_sha256": "",
                "sbom_json": {},
                "commit_sha": "new_sha",
                "ref": "v2",
                "package_version": "2.0",
                "environment_id": "env_new",
                "manager": "pip",
                "base_version": "2.0",
            },
        ]
        with mock.patch.dict(
            os.environ,
            {
                "SCIPAL_CODE_READ_DSN": "read-dsn",
                "SCIPAL_CODE_WRITE_DSN": "write-dsn",
                "SCIPAL_INTERNAL_TOKEN": "test-token",
            },
        ):
            with mock.patch("code_rag.api._search", return_value=hits):
                with mock.patch("code_rag.api.connection", return_value=connection):
                    with mock.patch(
                        "code_rag.api.record_event", return_value="evt"
                    ):
                        response = self.client.post(
                            "/libraries/lib_1/search",
                            json={"query": "normalize", "snapshot_id": "snap_old"},
                        )
        self.assertEqual(response.status_code, 200)
        by_unit = {hit["unit_id"]: hit for hit in response.get_json()["hits"]}
        self.assertEqual(by_unit["u_old"]["commit_sha"], "old_sha")
        self.assertEqual(by_unit["u_new"]["commit_sha"], "new_sha")
        self.assertEqual(by_unit["u_old"]["package_version"], "1.0")
        self.assertEqual(by_unit["u_new"]["package_version"], "2.0")


if __name__ == "__main__":
    unittest.main()
