"""B2 artifact manifest contract tests."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from services.runtime.artifact_manifest import (
    ArtifactManifestError,
    collect_manifest_artifacts,
)
from services.runtime.nextflow_runner import NextflowBioRunner, NextflowConfig


class ArtifactManifestTest(unittest.TestCase):
    def test_collects_whitelisted_file_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            (job / "results").mkdir()
            target = job / "results" / "qc.tsv"
            target.write_bytes(b"metric\tvalue\n")
            calls = []
            refs = collect_manifest_artifacts(
                job,
                {"artifacts": [{"path": "results/qc.tsv", "media_type": "text/tab-separated-values"}]},
                lambda artifact_id, data, media_type: calls.append((artifact_id, len(data), media_type)),
            )
            self.assertEqual(refs[0].media_type, "text/tab-separated-values")
            self.assertEqual(refs[0].sha256, hashlib.sha256(target.read_bytes()).hexdigest())
            self.assertEqual(calls[0][1], len(b"metric\tvalue\n"))

    def test_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ArtifactManifestError):
                collect_manifest_artifacts(tmp, {"artifacts": [{"path": "../secret.txt"}]}, lambda *a: None)

    def test_missing_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ArtifactManifestError):
                collect_manifest_artifacts(tmp, {"artifacts": [{"path": "missing.txt"}]}, lambda *a: None)

    def test_nextflow_collect_uses_artifact_sink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = root / "nf_1"
            (job / "results").mkdir(parents=True)
            (job / "job.json").write_text(json.dumps({"status": "completed"}), encoding="utf-8")
            (job / "result.json").write_text(json.dumps({
                "actual": {"ok": True}, "metrics": {"x": 1},
                "artifacts": [{"path": "results/a.tsv", "media_type": "text/plain", "role": "output"}],
            }), encoding="utf-8")
            (job / "results" / "a.tsv").write_bytes(b"a\n")
            calls = []
            runner = NextflowBioRunner(NextflowConfig(
                job_root=str(root),
                artifact_sink=lambda *args: calls.append(args),
            ))
            result = runner.collect("nf_1")
            self.assertEqual(result.status, "completed")
            self.assertEqual(len(result.artifact_refs), 1)
            self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
