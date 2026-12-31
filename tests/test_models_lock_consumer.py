"""P2-03: models.lock.json is validated at runtime."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from services.security.model_lock import (
    ModelLockError,
    model_revision,
    validate_local_model_files,
    validate_models_lock,
)


class ModelsLockConsumerTests(unittest.TestCase):
    def test_repository_lock_is_valid(self) -> None:
        models = validate_models_lock()
        self.assertGreaterEqual(len(models), 3)

    def test_bad_revision_or_duplicate_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            path = Path(tmp) / "models.lock.json"
            path.write_text(json.dumps({
                "models": [
                    {"name": "a", "revision": "x" * 40},
                    {"name": "a", "revision": "y" * 40},
                ]
            }), encoding="utf-8")
            with self.assertRaises(ModelLockError):
                validate_models_lock(path)

    def test_missing_lock_file_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            with self.assertRaises(ModelLockError):
                validate_models_lock(Path(tmp) / "models.lock.json")

    def test_revision_override_must_match_lock(self) -> None:
        with mock.patch.dict(
            os.environ,
            {"SCIPAL_EMBEDDING_REVISION": "f" * 40},
            clear=False,
        ):
            with self.assertRaises(ModelLockError):
                model_revision(
                    "BAAI/bge-base-en-v1.5",
                    env_name="SCIPAL_EMBEDDING_REVISION",
                )
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SCIPAL_EMBEDDING_REVISION", None)
            revision = model_revision(
                "BAAI/bge-base-en-v1.5",
                env_name="SCIPAL_EMBEDDING_REVISION",
            )
        self.assertEqual(revision, "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a")

    def test_local_model_files_are_hash_checked(self) -> None:
        good = b"locked-weights"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp)
            lock = root / "models.lock.json"
            lock.write_text(json.dumps({
                "models": [{
                    "name": "test/model",
                    "revision": "a" * 40,
                    "files": {"weights.bin": hashlib.sha256(good).hexdigest()},
                }],
            }), encoding="utf-8")
            model = root / "model"
            model.mkdir()
            (model / "weights.bin").write_bytes(b"tampered")
            with self.assertRaises(ModelLockError):
                validate_local_model_files(model, "test/model", lock_path=lock)
            (model / "weights.bin").write_bytes(good)
            validate_local_model_files(model, "test/model", lock_path=lock)


if __name__ == "__main__":
    unittest.main()
