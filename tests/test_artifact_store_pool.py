"""Artifact payload store pool contract (W4 H3)."""
from __future__ import annotations

import unittest
from unittest import mock

from services.artifacts import store


class _Cursor:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class _Conn:
    def __init__(self, rows):
        self.rows = list(rows)
        self.commits = 0
        self.rollbacks = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, *args, **kwargs):
        return _Cursor(self.rows.pop(0))

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


class ArtifactStorePoolTest(unittest.TestCase):
    def test_get_uses_dict_rows(self):
        conn = _Conn([{
            "artifact_id": "a1",
            "content": b"x",
            "media_type": "text/plain",
            "size_bytes": 1,
            "sha256": "h",
            "created_at": None,
        }])
        with mock.patch.object(store, "pg_connection", return_value=conn), \
             mock.patch.object(store, "dsn", return_value="postgresql://test"):
            result = store.get("a1")
        self.assertEqual(result["artifact_id"], "a1")
        self.assertEqual(result["content"], b"x")

    def test_put_existing_hash_mismatch_raises(self):
        conn = _Conn([
            None,
            {"artifact_id": "a1", "sha256": "other", "size_bytes": 1, "media_type": "text/plain"},
        ])
        with mock.patch.object(store, "pg_connection", return_value=conn), \
             mock.patch.object(store, "dsn", return_value="postgresql://test"):
            with self.assertRaises(ValueError):
                store.put("a1", b"x")


if __name__ == "__main__":
    unittest.main()
