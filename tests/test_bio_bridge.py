"""Bio bridge runtime contract tests."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from agent_plugins._sdk.bridge import BioBridge
from agent_plugins._sdk.contracts import BioArtifact, BioFailure

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "agent_plugins" / "_sdk" / "fixtures"


class DummyPlugin:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.called = False

    def run(self, request):
        self.called = True
        if self.error:
            raise self.error
        return self.result


def _input() -> dict:
    return json.loads((FIXTURES / "bio_input.json").read_text(encoding="utf-8"))


def _artifact() -> dict:
    return json.loads((FIXTURES / "bio_artifact.json").read_text(encoding="utf-8"))


class BioBridgeTest(unittest.TestCase):
    def test_valid_artifact(self):
        bridge = BioBridge(DummyPlugin(result=BioArtifact.from_dict(_artifact())))
        result = bridge.dispatch(_input())
        self.assertIsInstance(result, BioArtifact)
        self.assertEqual(result.source_tool, "scanpy")

    def test_out_of_scope_rejected_without_calling_plugin(self):
        plugin = DummyPlugin(result=BioArtifact.from_dict(_artifact()))
        payload = _input()
        payload["analysis_type"] = "clinical_trial"
        result = BioBridge(plugin).dispatch(payload)
        self.assertIsInstance(result, BioFailure)
        self.assertEqual(result.code, "scope_rejected")
        self.assertFalse(plugin.called)

    def test_native_exception_becomes_failure(self):
        plugin = DummyPlugin(error=MemoryError("out of memory"))
        result = BioBridge(plugin).dispatch(_input())
        self.assertIsInstance(result, BioFailure)
        self.assertEqual(result.code, "tool_error")
        self.assertTrue(result.retryable)

    def test_free_text_output_is_rejected(self):
        result = BioBridge(DummyPlugin(result="free text conclusion")).dispatch(_input())
        self.assertIsInstance(result, BioFailure)
        self.assertEqual(result.code, "tool_error")

    def test_state_in_artifact_is_rejected(self):
        artifact = _artifact()
        artifact["claim_status"] = "accepted"
        result = BioBridge(DummyPlugin(result=artifact)).dispatch(_input())
        self.assertIsInstance(result, BioFailure)
        self.assertEqual(result.code, "tool_error")

    def test_failure_envelope_passes_through(self):
        result = BioBridge(
            DummyPlugin(result=BioFailure(code="partial", message="partial result"))
        ).dispatch(_input())
        self.assertIsInstance(result, BioFailure)
        self.assertEqual(result.code, "partial")

    def test_bad_input_is_rejected(self):
        result = BioBridge(DummyPlugin(result=_artifact())).dispatch({"hypothesis_id": ""})
        self.assertIsInstance(result, BioFailure)
        self.assertEqual(result.code, "invalid_input")


if __name__ == "__main__":
    unittest.main()
