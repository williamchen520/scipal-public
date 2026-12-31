"""H5.1: snapshot binding and hash-verified full-file reads."""

from __future__ import annotations

import hashlib
import unittest
from unittest import mock

from code_rag.context import build_context
from code_rag.full_file import (
    CodeFileError,
    get_file_for_unit,
    get_full_file,
    get_snapshot,
)
from code_rag.parsers import parse_python


class _Result:
    def __init__(self, rows):
        self.rows = list(rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return list(self.rows)


class _Conn:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        if not self.results:
            raise AssertionError("unexpected query")
        return _Result(self.results.pop(0))


SOURCE = "import scanpy as sc\n\n\ndef normalize():\n    return 1\n"
DIGEST = hashlib.sha256(SOURCE.encode("utf-8")).hexdigest()

SNAPSHOT = {
    "snapshot_id": "snap_1",
    "source_id": "src_1",
    "library_id": "lib_1",
    "commit_sha": "deadbeef",
    "ref": "v1.0.0",
    "package_version": "1.0.0",
    "is_active": True,
    "repo_url": "https://example.org/pkg",
    "license": "MIT",
    "source_type": "git",
    "archive_sha256": "",
}

FILE = {
    "file_id": "file_1",
    "path": "pkg/normalize.py",
    "language": "python",
    "content_hash": DIGEST,
}

FILE_UNIT = {
    "unit_id": "unit_file_1",
    "unit_type": "file",
    "text": SOURCE,
    "start_line": 1,
    "end_line": SOURCE.count("\n") + 1,
}


class FullFileReadTests(unittest.TestCase):
    def test_snapshot_reads_explicit_inactive_binding(self) -> None:
        conn = _Conn([[{**SNAPSHOT, "snapshot_id": "snap_old", "is_active": False}]])
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            result = get_snapshot(
                "lib_1", snapshot_id="snap_old", dsn="dsn"
            )
        self.assertEqual(result["kind"], "code_snapshot")
        self.assertEqual(result["snapshot_id"], "snap_old")
        self.assertFalse(result["is_active"])
        self.assertEqual(result["commit_sha"], "deadbeef")
        self.assertEqual(result["package_version"], "1.0.0")
        self.assertEqual(conn.calls[0][1], ("lib_1", "snap_old"))

    def test_missing_active_snapshot_fails_explicitly(self) -> None:
        conn = _Conn([[]])
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            with self.assertRaises(CodeFileError) as caught:
                get_snapshot("lib_1", dsn="dsn")
        self.assertEqual(caught.exception.code, "active_snapshot_not_found")

    def test_missing_explicit_snapshot_fails_explicitly(self) -> None:
        conn = _Conn([[]])
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            with self.assertRaises(CodeFileError) as caught:
                get_snapshot("lib_1", snapshot_id="snap_missing", dsn="dsn")
        self.assertEqual(caught.exception.code, "snapshot_not_found")

    def test_full_file_returns_complete_text_with_verified_binding(self) -> None:
        conn = _Conn([[SNAPSHOT], [FILE], [FILE_UNIT]])
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            result = get_full_file(
                "lib_1", "pkg/normalize.py", snapshot_id="snap_1", dsn="dsn"
            )
        self.assertEqual(result["kind"], "code_full_file")
        self.assertEqual(result["text"], SOURCE)
        self.assertTrue(result["full_file"])
        self.assertTrue(result["hash_verified"])
        self.assertEqual(result["unit_type"], "file")
        self.assertEqual(result["unit_id"], "unit_file_1")
        self.assertEqual(result["content_hash"], DIGEST)
        self.assertEqual(result["computed_content_hash"], DIGEST)
        self.assertEqual(result["snapshot_id"], "snap_1")
        self.assertEqual(result["commit_sha"], "deadbeef")
        self.assertEqual(result["package_version"], "1.0.0")
        self.assertNotIn("snippet", result)
        self.assertEqual(conn.calls[1][1], ("lib_1", "snap_1", "pkg/normalize.py"))
        self.assertEqual(conn.calls[2][1], ("lib_1", "snap_1", "file_1"))
        self.assertIn("unit_type='file'", conn.calls[2][0])

    def test_missing_file_unit_never_falls_back_to_snippet(self) -> None:
        conn = _Conn([[SNAPSHOT], [FILE], []])
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            with self.assertRaises(CodeFileError) as caught:
                get_full_file(
                    "lib_1",
                    "pkg/normalize.py",
                    snapshot_id="snap_1",
                    dsn="dsn",
                )
        self.assertEqual(caught.exception.code, "full_file_missing")
        self.assertIn("refusing to substitute a snippet", str(caught.exception))

    def test_hash_mismatch_rejects_full_file(self) -> None:
        conn = _Conn(
            [
                [SNAPSHOT],
                [{**FILE, "content_hash": "0" * 64}],
                [FILE_UNIT],
            ]
        )
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            with self.assertRaises(CodeFileError) as caught:
                get_full_file(
                    "lib_1",
                    "pkg/normalize.py",
                    snapshot_id="snap_1",
                    dsn="dsn",
                )
        self.assertEqual(caught.exception.code, "content_hash_mismatch")
        self.assertIn(DIGEST, str(caught.exception))

    def test_duplicate_full_file_units_are_rejected(self) -> None:
        conn = _Conn(
            [
                [SNAPSHOT],
                [FILE],
                [FILE_UNIT, {**FILE_UNIT, "unit_id": "unit_file_2"}],
            ]
        )
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            with self.assertRaises(CodeFileError) as caught:
                get_full_file(
                    "lib_1",
                    "pkg/normalize.py",
                    snapshot_id="snap_1",
                    dsn="dsn",
                )
        self.assertEqual(caught.exception.code, "full_file_ambiguous")

    def test_symbol_unit_resolves_to_full_file(self) -> None:
        unit_row = {
            "unit_id": "unit_symbol_1",
            "symbol_name": "normalize",
            "unit_type": "function",
            "snapshot_id": "snap_1",
            "start_line": 4,
            "end_line": 5,
            "file_id": "file_1",
            "library_id": "lib_1",
            "path": "pkg/normalize.py",
            "file_snapshot_id": "snap_1",
            "file_library_id": "lib_1",
        }
        conn = _Conn(
            [[unit_row], [SNAPSHOT], [FILE], [FILE_UNIT]]
        )
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            result = get_file_for_unit(
                "lib_1", "unit_symbol_1", snapshot_id="snap_1", dsn="dsn"
            )
        self.assertEqual(result["text"], SOURCE)
        self.assertEqual(result["requested_unit"]["symbol_name"], "normalize")
        self.assertEqual(result["requested_unit"]["unit_type"], "function")
        self.assertEqual(result["unit_type"], "file")
        self.assertEqual(conn.calls[0][1], ("unit_symbol_1", "lib_1"))

    def test_unit_not_found_is_explicit(self) -> None:
        conn = _Conn([[]])
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            with self.assertRaises(CodeFileError) as caught:
                get_file_for_unit("lib_1", "unit_missing", dsn="dsn")
        self.assertEqual(caught.exception.code, "unit_not_found")

    def test_unit_snapshot_mismatch_is_explicit(self) -> None:
        unit_row = {
            "unit_id": "unit_symbol_1",
            "symbol_name": "normalize",
            "unit_type": "function",
            "snapshot_id": "snap_1",
            "start_line": 4,
            "end_line": 5,
            "file_id": "file_1",
            "library_id": "lib_1",
            "path": "pkg/normalize.py",
            "file_snapshot_id": "snap_1",
            "file_library_id": "lib_1",
        }
        conn = _Conn([[unit_row]])
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            with self.assertRaises(CodeFileError) as caught:
                get_file_for_unit(
                    "lib_1",
                    "unit_symbol_1",
                    snapshot_id="snap_other",
                    dsn="dsn",
                )
        self.assertEqual(caught.exception.code, "unit_snapshot_mismatch")

    def test_unit_file_binding_mismatch_is_explicit(self) -> None:
        unit_row = {
            "unit_id": "unit_symbol_1",
            "symbol_name": "normalize",
            "unit_type": "function",
            "snapshot_id": "snap_1",
            "start_line": 4,
            "end_line": 5,
            "file_id": "file_1",
            "library_id": "lib_1",
            "path": "pkg/normalize.py",
            "file_snapshot_id": "snap_other",
            "file_library_id": "lib_1",
        }
        conn = _Conn([[unit_row]])
        with mock.patch("code_rag.full_file.connection", return_value=conn):
            with self.assertRaises(CodeFileError) as caught:
                get_file_for_unit("lib_1", "unit_symbol_1", dsn="dsn")
        self.assertEqual(caught.exception.code, "unit_file_binding_mismatch")


class ContextBindingTests(unittest.TestCase):
    def test_context_exposes_snapshot_binding_and_full_file_availability(self) -> None:
        unit_row = {
            "unit_id": "unit_fn",
            "symbol_name": "normalize",
            "unit_type": "function",
            "path": "pkg/normalize.py",
            "start_line": 4,
            "end_line": 5,
            "file_id": "file_1",
            "content_hash": DIGEST,
            "snapshot_id": "snap_1",
            "source_id": "src_1",
            "commit_sha": "deadbeef",
            "ref": "v1.0.0",
            "package_version": "1.0.0",
            "text": "def normalize():\n    return 1\n",
        }
        conn = _Conn(
            [
                [unit_row],
                [{"unit_id": "unit_file_1", "text": SOURCE}],
                [],
            ]
        )
        with mock.patch("code_rag.context.connection", return_value=conn):
            result = build_context(
                unit_id="unit_fn",
                library_id="lib_1",
                dsn="dsn",
            )
        unit = result["unit"]
        self.assertEqual(unit["snapshot_id"], "snap_1")
        self.assertEqual(unit["content_hash"], DIGEST)
        self.assertEqual(unit["commit_sha"], "deadbeef")
        self.assertEqual(unit["package_version"], "1.0.0")
        self.assertTrue(unit["full_file_available"])
        self.assertEqual(unit["full_file_unit_id"], "unit_file_1")
        self.assertEqual(result["imports"], ["import scanpy as sc"])
        self.assertEqual(conn.calls[1][1], ("lib_1", "snap_1", "file_1"))


class ParserFullTextTests(unittest.TestCase):
    def test_file_unit_contains_the_complete_source(self) -> None:
        units, _ = parse_python(SOURCE, "pkg/normalize.py")
        file_unit = next(unit for unit in units if unit.unit_type == "file")
        self.assertEqual(file_unit.text, SOURCE)
        self.assertEqual(file_unit.start_line, 1)
        self.assertEqual(file_unit.end_line, SOURCE.count("\n") + 1)


if __name__ == "__main__":
    unittest.main()
