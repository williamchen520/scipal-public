"""B5: code source materialization, license/SBOM and provenance."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from code_rag.source_ingest import SourceIngestError, materialize_source
from code_rag.source_meta import build_sbom, detect_license


def make_zip(path: Path, *, traversal: bool = False) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("demo/LICENSE", "MIT License\nPermission is hereby granted, free of charge")
        archive.writestr("demo/requirements.txt", "requests==2.31.0\nnumpy>=1.26\n")
        archive.writestr("demo/pkg/__init__.py", "def qc():\n    return 1\n")
        if traversal:
            archive.writestr("../evil.txt", "bad")


class CodeSourceIngestTest(unittest.TestCase):
    def test_build_sbom_from_manifests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "requirements.txt").write_text("requests==2.31.0\n", encoding="utf-8")
            (root / "package.json").write_text(json.dumps({"dependencies": {"left-pad": "1.3.0"}}), encoding="utf-8")
            sbom = build_sbom(root, name="demo", version="1.2.3")
            names = {item["name"]: item["version"] for item in sbom["components"]}
            self.assertEqual(names["requests"], "2.31.0")
            self.assertEqual(names["left-pad"], "1.3.0")
            self.assertEqual(sbom["bomFormat"], "CycloneDX")
            self.assertEqual(sbom["metadata"]["component"]["version"], "1.2.3")

    def test_materialize_zip_pins_license_and_sbom(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "demo.zip"
            make_zip(archive)
            source = materialize_source("zip", str(archive), str(Path(tmp) / "work"), commit="sha256:" + "c" * 64)
            self.assertEqual(source.source_type, "zip")
            self.assertEqual(source.license, "MIT")
            self.assertTrue(source.repo_path.endswith("demo"))
            self.assertEqual(source.archive_sha256, "sha256:" + __import__("hashlib").sha256(archive.read_bytes()).hexdigest())
            self.assertEqual(source.commit_sha, "sha256:" + "c" * 64)
            names = {item["name"] for item in source.sbom["components"]}
            self.assertIn("requests", names)

    def test_zip_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.zip"
            make_zip(archive, traversal=True)
            with self.assertRaises(SourceIngestError):
                materialize_source("zip", str(archive), str(Path(tmp) / "work"))

    def test_unsupported_source(self):
        with self.assertRaises(SourceIngestError):
            materialize_source("gitlab", "x", "work")

    def test_search_enrichment_includes_provenance(self):
        from code_rag.api import create_app

        class Result:
            def fetchone(self):
                return {
                    "repo_url": "https://github.com/example/demo",
                    "license": "MIT",
                    "source_type": "github",
                    "archive_sha256": "",
                    "sbom_json": {"bomFormat": "CycloneDX", "components": []},
                    "commit_sha": "abc123",
                    "ref": "v1.0.0",
                    "package_version": "",
                    "environment_id": "env_1",
                    "manager": "requirements.txt",
                    "base_version": "v1.0.0",
                }

        class Conn:
            def execute(self, *args, **kwargs):
                return Result()

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        client = create_app().test_client()
        with mock.patch.dict(
            os.environ,
            {
                "SCIPAL_CODE_WRITE_DSN": "postgresql://write",
                "SCIPAL_INTERNAL_TOKEN": "test-token",
                "SCIPAL_CODE_WORKSPACE_REQUIRED": "0",
            },
        ), \
             mock.patch("code_rag.api._search", return_value=[{"path": "pkg/x.py", "symbol_name": "qc"}]), \
             mock.patch("code_rag.api.connection", return_value=Conn()), \
             mock.patch("code_rag.api.record_event", return_value="evt_1"):
            response = client.post(
                "/libraries/lib_1/search",
                headers={"X-SCIPAL-Internal-Token": "test-token"},
                json={"query": "qc"},
            )
        self.assertEqual(response.status_code, 200)
        hit = response.get_json()["hits"][0]
        self.assertEqual(hit["license"], "MIT")
        self.assertEqual(hit["commit_sha"], "abc123")
        self.assertEqual(hit["source_type"], "github")
        self.assertEqual(hit["repo_url"], "https://github.com/example/demo")


if __name__ == "__main__":
    unittest.main()
