from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from services.db.pg_pool import (
    PooledConnection,
    harness_connection,
    pg_connection,
    pool_settings,
)


class FakeConnection:
    def __init__(self):
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.executed = []
        self.cursor_instance = FakeCursor()

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True

    def execute(self, query, params=None, **kwargs):
        self.executed.append((query, params))
        return self.cursor_instance

    def cursor(self, *args, **kwargs):
        return self.cursor_instance


class FakeCursor:
    def __init__(self):
        self.executed = []
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True
        return False

    def execute(self, query, params=None, **kwargs):
        self.executed.append((query, params))
        return self

    def executemany(self, query, params_seq, **kwargs):
        self.executed.append((query, params_seq))
        return self


class FakePool:
    def __init__(self):
        self.returned = []

    def putconn(self, conn):
        self.returned.append(conn)


class PgPoolTests(unittest.TestCase):
    def test_settings_from_env(self):
        with patch.dict(
            os.environ,
            {"SCIPAL_PG_POOL_MIN": "2", "SCIPAL_PG_POOL_MAX": "24", "SCIPAL_PG_POOL_TIMEOUT": "3.5"},
        ):
            cfg = pool_settings()
        self.assertEqual(cfg["min_size"], 2)
        self.assertEqual(cfg["max_size"], 24)
        self.assertEqual(cfg["timeout"], 3.5)

    def test_lease_commits_and_returns_to_pool(self):
        pool, conn = FakePool(), FakeConnection()
        with PooledConnection(pool, conn) as lease:
            self.assertIs(lease._conn, conn)
        self.assertEqual(conn.commits, 1)
        self.assertEqual(pool.returned, [conn])

    def test_lease_rolls_back_on_error(self):
        pool, conn = FakePool(), FakeConnection()
        with self.assertRaises(RuntimeError):
            with PooledConnection(pool, conn):
                raise RuntimeError("boom")
        self.assertEqual(conn.rollbacks, 1)
        self.assertEqual(pool.returned, [conn])

    def test_close_rolls_back_uncommitted(self):
        pool, conn = FakePool(), FakeConnection()
        PooledConnection(pool, conn).close()
        self.assertEqual(conn.commits, 0)
        self.assertEqual(conn.rollbacks, 1)
        self.assertEqual(pool.returned, [conn])

    def test_explicit_commit_then_close_does_not_recommit(self):
        pool, conn = FakePool(), FakeConnection()
        lease = PooledConnection(pool, conn)
        lease.commit()
        lease.close()
        self.assertEqual(conn.commits, 1)
        self.assertEqual(conn.rollbacks, 1)

    def test_requires_dsn(self):
        with patch.dict(os.environ, {"SCIPAL_PG_DSN": ""}, clear=False):
            with self.assertRaises(RuntimeError):
                pg_connection()

    def test_harness_connection_prefers_dedicated_dsn(self):
        with patch.dict(os.environ, {
            "SCIPAL_HARNESS_DSN": "postgresql://harness",
            "SCIPAL_CORE_DSN": "postgresql://core",
        }), patch("services.db.pg_pool.pg_connection") as connect:
            harness_connection()
        connect.assert_called_once_with("postgresql://harness")

    def test_execute_emits_sql_statement_span(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "runtime.jsonl"
            lease = PooledConnection(FakePool(), FakeConnection())
            with patch.dict(os.environ, {"SCIPAL_CODEGRAPH_TRACE": str(target)}):
                lease.execute("SELECT * FROM papers WHERE id = %s", ("p1",))
            rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(rows[0]["kind"], "db")
        self.assertEqual(rows[0]["name"], "db.sql")
        self.assertEqual(rows[0]["attributes"]["operation"], "SELECT")
        self.assertIn("FROM papers", rows[0]["attributes"]["statement"])

    def test_cursor_execute_emits_sql_statement_span(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "runtime.jsonl"
            conn = FakeConnection()
            lease = PooledConnection(FakePool(), conn)
            with patch.dict(os.environ, {"SCIPAL_CODEGRAPH_TRACE": str(target)}):
                with lease.cursor() as cursor:
                    cursor.execute("UPDATE papers SET title = %s", ("new",))
            rows = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(rows[0]["kind"], "db")
        self.assertEqual(rows[0]["attributes"]["operation"], "UPDATE")
        self.assertEqual(conn.cursor_instance.executed[0][0], "UPDATE papers SET title = %s")


if __name__ == "__main__":
    unittest.main()
