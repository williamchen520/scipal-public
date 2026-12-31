"""P1-04 regression tests: workspace-scoped code-api tokens."""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from code_rag.api import create_app


class CodeApiTokenScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.client = self.app.test_client()

    def _env(self, tokens: dict, internal: str = "shared"):
        return {
            "SCIPAL_CODE_TOKENS": json.dumps(tokens),
            "SCIPAL_INTERNAL_TOKEN": internal,
            "SCIPAL_CODE_WORKSPACE_REQUIRED": "1",
            "SCIPAL_CODE_READ_DSN": "",
            "SCIPAL_CODE_WRITE_DSN": "",
            "SCIPAL_CODE_DSN": "",
        }

    def _get(self, path: str, token: str, workspace: str = ""):
        headers = {"X-SCIPAL-Internal-Token": token}
        if workspace:
            headers["X-SCIPAL-Workspace-Id"] = workspace
        return self.client.get(path, headers=headers)

    def test_workspace_scoped_token_cannot_access_other_workspace(self) -> None:
        env = self._env({"tok_a": {"workspace_id": "ws_a"}})
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "code_rag.api.authorize_library", return_value=True
        ) as authorize:
            response = self._get("/libraries/lib_a/status", "tok_a", "ws_b")
        self.assertEqual(response.status_code, 403)
        authorize.assert_not_called()

    def test_shared_token_rejected_when_scoped_tokens_configured(self) -> None:
        env = self._env({"tok_a": {"workspace_id": "ws_a"}})
        with mock.patch.dict(os.environ, env, clear=False):
            response = self._get("/libraries/lib_a/status", "shared", "ws_a")
        self.assertEqual(response.status_code, 401)

    def test_library_scope_is_enforced(self) -> None:
        env = self._env({
            "tok_a": {"workspace_id": "ws_a", "library_ids": ["lib_a"]},
        })
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "code_rag.api.authorize_library", return_value=True
        ):
            response = self._get("/libraries/lib_b/status", "tok_a", "ws_a")
        self.assertEqual(response.status_code, 403)

    def test_matching_workspace_and_library_passes_gate(self) -> None:
        env = self._env({"tok_a": {"workspace_id": "ws_a"}})
        fake_conn = mock.MagicMock()
        fake_conn.__enter__.return_value = fake_conn
        fake_conn.execute.return_value.fetchone.side_effect = [
            {"snapshot_id": "snap_a"}, {"n": 1}, {"n": 1},
        ]
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "code_rag.api.authorize_library", return_value=True
        ) as authorize, mock.patch(
            "code_rag.api.health", return_value={"ok": True}
        ), mock.patch("code_rag.api.connection", return_value=fake_conn):
            response = self._get("/libraries/lib_a/status", "tok_a", "ws_a")
        self.assertEqual(response.status_code, 200)
        authorize.assert_called_once_with("lib_a", "ws_a")

    def test_library_mapping_must_authorize_workspace(self) -> None:
        env = self._env({"tok_a": {"workspace_id": "ws_a"}})
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "code_rag.api.authorize_library", return_value=False
        ):
            response = self._get("/libraries/lib_a/status", "tok_a", "ws_a")
        self.assertEqual(response.status_code, 403)

    def test_invalid_token_configuration_fails_closed(self) -> None:
        env = self._env({"tok_a": {"library_ids": ["lib_a"]}})
        with mock.patch.dict(os.environ, env, clear=False):
            response = self._get("/libraries/lib_a/status", "tok_a", "ws_a")
        self.assertEqual(response.status_code, 503)

    def test_health_route_accepts_scoped_token(self) -> None:
        env = self._env({"tok_a": {"workspace_id": "ws_a"}})
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "code_rag.api.health", return_value={"ok": True}
        ):
            response = self._get("/health", "tok_a")
        self.assertEqual(response.status_code, 200)

    def test_libraries_list_is_limited_to_token_workspaces(self) -> None:
        env = self._env({"tok_a": {"workspace_id": "ws_a"}})
        fake_conn = mock.MagicMock()
        fake_conn.__enter__.return_value = fake_conn
        fake_conn.execute.return_value.fetchall.return_value = [
            {"library_id": "lib_a", "repo_url": "", "license": "", "snapshot_id": "s1",
             "commit_sha": "a", "units": 1, "files": 1},
            {"library_id": "lib_b", "repo_url": "", "license": "", "snapshot_id": "s2",
             "commit_sha": "b", "units": 1, "files": 1},
        ]
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "code_rag.api.connection", return_value=fake_conn
        ), mock.patch(
            "code_rag.api.authorize_library",
            side_effect=lambda library_id, workspace: (library_id, workspace) == ("lib_a", "ws_a"),
        ):
            response = self._get("/libraries", "tok_a")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [row["library_id"] for row in response.get_json()["libraries"]],
            ["lib_a"],
        )

    def test_execution_workspace_must_match_scoped_token(self) -> None:
        env = self._env({"tok_a": {"workspace_id": "ws_a"}})
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "code_rag.api.authorize_library", return_value=True,
        ):
            response = self.client.post(
                "/libraries/lib_a/executions",
                headers={
                    "X-SCIPAL-Internal-Token": "tok_a",
                    "X-SCIPAL-Workspace-Id": "ws_a",
                },
                json={"workspace_id": "ws_b"},
            )
        self.assertEqual(response.status_code, 403)

    def test_execution_body_workspace_must_match_header(self) -> None:
        env = {
            "SCIPAL_CODE_TOKENS": "",
            "SCIPAL_INTERNAL_TOKEN": "shared",
            "SCIPAL_CODE_WORKSPACE_REQUIRED": "1",
            "SCIPAL_CODE_READ_DSN": "",
            "SCIPAL_CODE_WRITE_DSN": "",
            "SCIPAL_CODE_DSN": "",
        }
        with mock.patch.dict(os.environ, env, clear=False), mock.patch(
            "code_rag.api.authorize_library", return_value=True,
        ):
            response = self.client.post(
                "/libraries/lib_a/executions",
                headers={
                    "X-SCIPAL-Internal-Token": "shared",
                    "X-SCIPAL-Workspace-Id": "ws_a",
                },
                json={"workspace_id": "ws_b"},
            )
        self.assertEqual(response.status_code, 400)

    def test_production_requires_scoped_code_tokens(self) -> None:
        for env in (
            {"APP_MODE": "PROD_MODE", "SCIPAL_ENV": "", "SCIPAL_CODE_TOKENS": ""},
            {"APP_MODE": "DEV_MODE", "SCIPAL_ENV": "production", "SCIPAL_CODE_TOKENS": ""},
        ):
            with self.subTest(env=env):
                with mock.patch.dict(os.environ, env, clear=False):
                    with self.assertRaises(RuntimeError):
                        create_app()

    def test_production_with_scoped_tokens_starts(self) -> None:
        env = self._env({"tok_a": {"workspace_id": "ws_a"}})
        env["APP_MODE"] = "PROD_MODE"
        with mock.patch.dict(os.environ, env, clear=False):
            app = create_app()
        self.assertIsNotNone(app)


if __name__ == "__main__":
    unittest.main()
