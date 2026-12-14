"""Bounded trace tests without a live database."""

from __future__ import annotations

import unittest
from unittest import mock

from code_rag.trace import trace


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        if "SELECT snapshot_id" in sql:
            return _Result([{"snapshot_id": "snap_1"}])
        if "code_edges" in sql:
            return _Result([{"src_unit_id": "u1", "dst_unit_id": "u2", "relation": "calls", "confidence": "high"}, {"src_unit_id": "u2", "dst_unit_id": "u3", "relation": "calls", "confidence": "medium"}])
        return _Result([{"unit_id": "u1", "symbol_name": "a", "unit_type": "function", "start_line": 1, "end_line": 2, "path": "a.py"}, {"unit_id": "u2", "symbol_name": "b", "unit_type": "function", "start_line": 3, "end_line": 4, "path": "b.py"}])


class TraceTests(unittest.TestCase):
    def test_trace_is_bounded(self) -> None:
        with mock.patch("code_rag.trace.connection", return_value=_Conn()):
            result = trace(
                unit_id="u1",
                library_id="lib_1",
                direction="out",
                max_hops=2,
                max_nodes=2,
                dsn="postgresql://unused",
            )
        self.assertEqual(result["start"], "u1")
        self.assertTrue(result["truncated"])
        self.assertTrue(result["edges"])

    def test_invalid_direction(self) -> None:
        with self.assertRaises(ValueError):
            trace(unit_id="u1", library_id="lib_1", direction="sideways")


if __name__ == "__main__":
    unittest.main()
