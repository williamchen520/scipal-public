"""Regression tests for code RAG index health checks."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from unittest import mock

from scripts import code_health


class _Result:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return self.value

    def fetchall(self):
        return self.value if isinstance(self.value, list) else [self.value]


class _Conn:
    def __init__(self, value):
        self.value = value
        self.calls = []

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        return _Result(self.value)


class CodeHealthTest(unittest.TestCase):
    def test_check_library_accepts_dict_rows(self):
        code_conn = _Conn({"n": 5})
        bm25_conn = _Conn({"n": 5})
        result = code_health.check_library(
            code_conn,
            bm25_conn,
            {
                "library_id": "lib_1",
                "snapshot_id": "snap_1",
                "commit_sha": "abc123",
                "created_at": datetime.now(timezone.utc),
            },
            max_age_days=30,
            skip_graph=True,
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["units"], 5)
        self.assertEqual(result["bm25_units"], 5)
        self.assertEqual(result["library_id"], "lib_1")
        self.assertEqual(code_conn.calls[0][1], ("lib_1", "snap_1"))

    def test_graph_coverage_accepts_dict_rows(self):
        conn = _Conn({
            "dst_unit_id": "unit_1",
            "path": "pkg/a.py",
        })
        with mock.patch.object(
            code_health, "load", return_value=({"pkg/a.py": object()}, []),
        ):
            resolved, unresolved, coverage = code_health.graph_internal_coverage(conn, "lib_1")
        self.assertEqual(resolved, 1)
        self.assertEqual(unresolved, 0)
        self.assertEqual(coverage, 1.0)


if __name__ == "__main__":
    unittest.main()
