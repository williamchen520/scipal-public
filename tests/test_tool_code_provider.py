"""C8 tool-evidence provider tests."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from code_rag.code_intelligence import CodeIntelligence
from code_rag.architecture_diagnostics import FakeArchitectureDiagnosticsProvider
from services.agents.bio_code import CodeAnalysisRequest, CodeAuthoringRequest
from services.agents.tool_code import ToolCodeAuthoringProvider


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ToolCodeAuthoringProviderTest(unittest.TestCase):
    def _provider(self, root: Path, diagnostics=None) -> ToolCodeAuthoringProvider:
        _write(root, "pyproject.toml", "[project]\nname = 'bio-demo'\nversion = '1.0.0'\n")
        _write(root, "src/bio_demo/__init__.py", "__all__ = ['run']\n")
        _write(root, "src/bio_demo/core.py", "def run():\n    return 1\n")
        tools = CodeIntelligence(
            root, snapshot_id="snap_1", commit="abc", diagnostics=diagnostics,
        )
        def complete(system, user):
            return json.dumps({
                "summary": "tool evidence based proposal",
                "files": [{
                    "path": "src/bio_demo/run.py",
                    "content": "def run():\n    return 1\n",
                }],
                "citations": ["E1"],
            })
        return ToolCodeAuthoringProvider(tools, complete)

    def test_analyze_uses_tool_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = self._provider(Path(tmp))
            result = provider.analyze(CodeAnalysisRequest(target="run", top_k=3))
            self.assertEqual(result.package_version, "1.0.0")
            self.assertTrue(result.evidence_refs)
            self.assertEqual(result.provider, "tool_gateway")

    def test_propose_is_only_a_proposal(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = self._provider(Path(tmp))
            proposal = provider.propose(CodeAuthoringRequest(
                task="run", target_paths=("src/bio_demo/run.py",), top_k=3,
            ))
            self.assertEqual(proposal.files[0]["path"], "src/bio_demo/run.py")
            self.assertEqual(proposal.provider, "tool_gateway")
            self.assertTrue(proposal.code_digest)
            self.assertEqual(proposal.status, "proposed")

    def test_analysis_carries_architecture_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = self._provider(Path(tmp), diagnostics=FakeArchitectureDiagnosticsProvider({
                "diagnostics": [{
                    "id": "ARCH-1", "code": "architecture/boundary",
                    "severity": "warning", "message": "boundary violation",
                }],
                "summary": {"warnings": 1},
            }))
            result = provider.analyze(CodeAnalysisRequest(target="run", top_k=3))
            diagnostics = result.architecture_diagnostics
            self.assertTrue(diagnostics["available"])
            self.assertEqual(diagnostics["boundary_findings"], 1)
            self.assertTrue(provider.architecture_diagnostics()["available"])


if __name__ == "__main__":
    unittest.main()
