"""A0/A1 architecture diagnostics contract tests."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from code_rag.architecture_diagnostics import (
    ARCHIFY_COMMIT,
    FakeArchitectureDiagnosticsProvider,
    LiveArchifyDiagnosticsProvider,
    SnapshotArtifactDiagnosticsProvider,
    live_archify_provider_from_env,
    normalize_architecture_diagnostics,
)
from code_rag.code_intelligence import CodeIntelligence


def _raw() -> dict:
    return {
        "analysis": {"configDigest": "sha256:cfg", "coverage": {"files": 2}},
        "rules": ["architecture/boundary", "coupling/cycle"],
        "summary": {"errors": 0, "warnings": 2},
        "diagnostics": [
            {
                "id": "ARCH-1", "code": "architecture/boundary",
                "severity": "warning", "dimension": "architecture",
                "message": "boundary violation", "where": "services/a.py:1",
                "evidence": {"files": ["services/a.py"], "x": "a" * 5000},
            },
            {"id": "COUP-1", "code": "coupling/cycle", "severity": "warning"},
        ],
    }


class ArchitectureDiagnosticsTest(unittest.TestCase):
    def test_normalize_bounds_findings_and_evidence(self):
        result = normalize_architecture_diagnostics(
            _raw(), snapshot_id="snap_1", commit="abc", top_k=1,
        )
        self.assertTrue(result["available"])
        self.assertEqual(result["boundary_findings"], 1)
        self.assertEqual(result["total_findings"], 2)
        self.assertEqual(len(result["findings"]), 1)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["analysis"]["configDigest"], "sha256:cfg")
        self.assertTrue(result["findings"][0]["evidence"]["truncated"])

    def test_code_intelligence_tool_unavailable_without_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mod.py").write_text("def run():\n    return 1\n", encoding="utf-8")
            tools = CodeIntelligence(root, snapshot_id="snap_1", commit="abc")
            result = tools.invoke("architecture_diagnostics")
            self.assertFalse(result["available"])
            self.assertEqual(result["reason"], "diagnostics_not_configured")
            self.assertIn(
                "architecture_diagnostics",
                [item["name"] for item in tools.tool_catalog()],
            )

    def test_fake_provider_exposes_normalized_tool_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mod.py").write_text("def run():\n    return 1\n", encoding="utf-8")
            tools = CodeIntelligence(
                root, snapshot_id="snap_1", commit="abc",
                diagnostics=FakeArchitectureDiagnosticsProvider(_raw()),
            )
            result = tools.architecture_diagnostics(top_k=2)
            self.assertTrue(result["available"])
            self.assertEqual(result["snapshot_id"], "snap_1")
            self.assertEqual(result["commit"], "abc")
            self.assertEqual(result["total_findings"], 2)

    def test_snapshot_artifact_provider_binds_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mod.py").write_text("def run():\n    return 1\n", encoding="utf-8")
            artifact = root / "findings.json"
            artifact.write_text(json.dumps(_raw()), encoding="utf-8")
            provider = SnapshotArtifactDiagnosticsProvider(
                artifact, snapshot_id="snap_1", commit="abc",
            )
            tools = CodeIntelligence(
                root, snapshot_id="snap_1", commit="abc", diagnostics=provider,
            )
            result = tools.architecture_diagnostics(top_k=1)
            self.assertTrue(result["available"])
            self.assertEqual(result["snapshot_id"], "snap_1")
            other = CodeIntelligence(
                root, snapshot_id="snap_other", commit="abc", diagnostics=provider,
            ).architecture_diagnostics()
            self.assertFalse(other["available"])
            self.assertEqual(other["reason"], "snapshot_mismatch")

    def test_live_provider_is_disabled_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = LiveArchifyDiagnosticsProvider(
                tmp, tmp, Path(tmp) / "config.json", snapshot_id="snap_1",
            )
            result = provider.architecture_diagnostics(snapshot_id="snap_1")
        self.assertFalse(result["available"])
        self.assertEqual(result["reason"], "live_disabled")

    def test_live_provider_runs_pinned_sidecar(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archify = root / "archify"
            (archify / "archify" / "bin").mkdir(parents=True)
            (archify / "archify" / "bin" / "archify.mjs").write_text("", encoding="utf-8")
            config = root / "config.json"
            config.write_text("{}", encoding="utf-8")
            provider = LiveArchifyDiagnosticsProvider(
                root / "repo", archify, config,
                snapshot_id="snap_1", enabled=True,
            )

            def fake_run(command, **kwargs):
                out = Path(command[command.index("--out") + 1])
                out.mkdir(parents=True, exist_ok=True)
                (out / "findings.json").write_text(json.dumps(_raw()), encoding="utf-8")
                return mock.Mock(returncode=0, stdout="", stderr="")

            with mock.patch(
                "code_rag.architecture_diagnostics._git_head",
                return_value=ARCHIFY_COMMIT,
            ), mock.patch(
                "code_rag.architecture_diagnostics.shutil.which",
                return_value="node",
            ), mock.patch(
                "code_rag.architecture_diagnostics.subprocess.run",
                side_effect=fake_run,
            ):
                result = provider.architecture_diagnostics(snapshot_id="snap_1")
        self.assertTrue(result["available"])
        self.assertEqual(result["boundary_findings"], 1)
        self.assertEqual(result["snapshot_id"], "snap_1")

    def test_live_provider_feature_flag(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"SCIPAL_ARCHIFY_LIVE": ""},
        ):
            self.assertIsNone(live_archify_provider_from_env(tmp, tmp, tmp))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"SCIPAL_ARCHIFY_LIVE": "1"},
        ):
            provider = live_archify_provider_from_env(tmp, tmp, tmp)
            self.assertIsNotNone(provider)
            self.assertTrue(provider.enabled)


if __name__ == "__main__":
    unittest.main()
