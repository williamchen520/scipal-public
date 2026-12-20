"""A0/A1 architecture diagnostics contract tests."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from code_rag.architecture_diagnostics import (
    FakeArchitectureDiagnosticsProvider,
    SnapshotArtifactDiagnosticsProvider,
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


if __name__ == "__main__":
    unittest.main()
