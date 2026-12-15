"""P1-1: artifact object storage adapters."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.artifacts import store
from services.artifacts.object_store import (
    LocalObjectStore,
    ObjectStoreError,
    S3Config,
    S3ObjectStore,
    artifact_key,
)


class _Cursor:
    def __init__(self, row=None):
        self._row = row

    def fetchone(self):
        return self._row


class _Conn:
    def __init__(self, rows):
        self.rows = list(rows)
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, *args, **kwargs):
        return _Cursor(self.rows.pop(0))

    def commit(self):
        self.commits += 1


class ObjectStoreTest(unittest.TestCase):
    def test_local_round_trip_and_path_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            local = LocalObjectStore(tmp)
            local.put("artifacts/a1/abc", b"hello", "text/plain")
            self.assertTrue(local.exists("artifacts/a1/abc"))
            self.assertEqual(local.get("artifacts/a1/abc"), b"hello")
            local.delete("artifacts/a1/abc")
            self.assertFalse(local.exists("artifacts/a1/abc"))
            with self.assertRaises(ObjectStoreError):
                local.get("../escape")

    def test_s3_prefix_and_client(self) -> None:
        class Client:
            def __init__(self):
                self.put = {}
                self.deleted = []

            def put_object(self, **kwargs):
                self.put[kwargs["Key"]] = kwargs["Body"]

            def get_object(self, **kwargs):
                return {"Body": io.BytesIO(self.put[kwargs["Key"]])}

            def delete_object(self, **kwargs):
                self.deleted.append(kwargs["Key"])

            def head_object(self, **kwargs):
                if kwargs["Key"] not in self.put:
                    raise RuntimeError("missing")

        client = Client()
        s3 = S3ObjectStore(S3Config(bucket="b", prefix="scipal"))
        with mock.patch.object(s3, "_client", return_value=client):
            s3.put("artifacts/a1/x", b"data", "text/plain")
            self.assertEqual(s3.get("artifacts/a1/x"), b"data")
            self.assertTrue(s3.exists("artifacts/a1/x"))
            s3.delete("artifacts/a1/x")
            self.assertEqual(client.deleted, ["scipal/artifacts/a1/x"])

    def test_workspace_object_key_is_scoped(self) -> None:
        key = artifact_key("a1", "abc", "ws/acme")
        self.assertTrue(key.startswith("tenants/ws_acme/artifacts/a1/"))

    def test_store_object_path_and_legacy_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            local = LocalObjectStore(tmp)
            digest = store.sha256(b"hello")
            key = artifact_key("a1", digest)
            row = {
                "artifact_id": "a1", "content": None, "media_type": "text/plain",
                "size_bytes": 5, "sha256": digest, "created_at": None,
                "storage_kind": "local", "object_key": key,
            }
            conn = _Conn([None, row])
            with mock.patch.object(store, "configured_store", return_value=local), \
                 mock.patch.object(store, "pg_connection", return_value=conn), \
                 mock.patch.object(store, "dsn", return_value="postgresql://test"), \
                 mock.patch.dict(os.environ, {"SCIPAL_OBJECT_STORE_LOCAL_ROOT": tmp}):
                store.replace("a1", b"hello", "text/plain")
                result = store.get("a1")
            self.assertEqual(result["content"], b"hello")
            self.assertEqual(result["sha256"], digest)

    def test_migration_adds_storage_columns(self) -> None:
        text = Path("deploy/artifacts/002_object_store.sql").read_text(encoding="utf-8")
        self.assertIn("storage_kind", text)
        self.assertIn("object_key", text)
        self.assertIn("DROP NOT NULL", text)


if __name__ == "__main__":
    unittest.main()
