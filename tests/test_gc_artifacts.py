"""GC dry-run must never delete artifact payloads."""

from __future__ import annotations

import sys
import unittest
from datetime import datetime, timezone
from unittest import mock

from scripts import gc_artifacts


class _Cursor:
    def __init__(self, rows=None, one=None):
        self.rows = rows or []
        self.one = one

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.one


class _Conn:
    def __init__(self, rows=None, one=None):
        self.rows = rows
        self.one = one
        self.calls = []
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, *args):
        self.calls.append(sql)
        if "FROM publication.artifact_manifest" in sql:
            return _Cursor(rows=self.rows or [])
        if "SELECT storage_kind, object_key" in sql:
            return _Cursor(one=self.one)
        if "DELETE FROM artifact_payloads" in sql:
            return _Cursor(one=self.one)
        return _Cursor()

    def commit(self):
        self.commits += 1


class GcArtifactDryRunTest(unittest.TestCase):
    def test_dry_run_reports_without_delete(self):
        core = _Conn(rows=[("artifact_1", datetime.now(timezone.utc))])
        artifacts = _Conn(one=("postgres", None))
        with mock.patch.object(
            gc_artifacts.psycopg, "connect", side_effect=[core, artifacts]
        ), mock.patch.dict("os.environ", {
            "SCIPAL_CORE_DSN": "postgresql://core",
            "SCIPAL_ARTIFACTS_DSN": "postgresql://artifacts",
        }), mock.patch.object(sys, "argv", ["gc_artifacts.py"]):
            self.assertEqual(gc_artifacts.main(), 0)
        self.assertTrue(any("SELECT storage_kind" in sql for sql in artifacts.calls))
        self.assertFalse(any("DELETE FROM artifact_payloads" in sql for sql in artifacts.calls))


if __name__ == "__main__":
    unittest.main()
