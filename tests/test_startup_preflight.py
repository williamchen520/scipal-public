"""F-2/M-8: .env loading and PostgreSQL startup preflight."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from api_server_factory import load_project_env
from scripts.preflight_pg import check_postgres


class _FakeConnection:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, sql: str) -> None:
        self.calls.append(sql)


class StartupPreflightTests(unittest.TestCase):
    def test_load_project_env_does_not_override_shell_value(self) -> None:
        key = "SCIPAL_TEST_DOTENV_VALUE"
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text(f"{key}=from-file\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop(key, None)
                self.assertTrue(load_project_env(env_file))
                self.assertEqual(os.environ.get(key), "from-file")
            with mock.patch.dict(os.environ, {key: "from-shell"}, clear=False):
                self.assertTrue(load_project_env(env_file))
                self.assertEqual(os.environ.get(key), "from-shell")
                os.environ.pop(key, None)

    def test_preflight_requires_a_dsn(self) -> None:
        ok, message = check_postgres(env={})
        self.assertFalse(ok)
        self.assertIn("SCIPAL_CORE_DSN", message)

    def test_preflight_executes_select_one(self) -> None:
        connection = _FakeConnection()
        calls = []

        def connect(dsn, connect_timeout):
            calls.append((dsn, connect_timeout))
            return connection

        ok, message = check_postgres(
            env={"SCIPAL_CORE_DSN": "postgresql://user:secret@localhost/core"},
            connect=connect,
        )
        self.assertTrue(ok)
        self.assertIn("SCIPAL_CORE_DSN", message)
        self.assertEqual(connection.calls, ["SELECT 1"])
        self.assertEqual(calls[0][1], 5)
        self.assertNotIn("secret", message)

    def test_preflight_failure_is_actionable_and_does_not_echo_dsn(self) -> None:
        def connect(_dsn, connect_timeout):
            raise RuntimeError("connection refused")

        ok, message = check_postgres(
            env={"SCIPAL_PG_DSN": "postgresql://user:secret@localhost/core"},
            connect=connect,
        )
        self.assertFalse(ok)
        self.assertIn("PostgreSQL preflight failed", message)
        self.assertIn("SCIPAL_PG_DSN", message)
        self.assertNotIn("secret", message)

    def test_preflight_can_be_explicitly_skipped_for_offline_smoke(self) -> None:
        ok, message = check_postgres(env={"SCIPAL_SKIP_PG_PREFLIGHT": "1"})
        self.assertTrue(ok)
        self.assertIn("skipped", message)


if __name__ == "__main__":
    unittest.main()
