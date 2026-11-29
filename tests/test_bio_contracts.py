"""Bio SDK contracts: artifact-only and no state ownership."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from agent_plugins._sdk.contracts import (
    BioArtifact,
    BioContractError,
    BioFailure,
    BioInput,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "agent_plugins" / "_sdk" / "fixtures"


class BioContractTest(unittest.TestCase):
    def test_fixtures_roundtrip(self):
        request = BioInput.from_dict(json.loads((FIXTURES / "bio_input.json").read_text(encoding="utf-8")))
        artifact = BioArtifact.from_dict(json.loads((FIXTURES / "bio_artifact.json").read_text(encoding="utf-8")))
        self.assertEqual(request.hypothesis_id, "hyp_bio_001")
        self.assertEqual(artifact.evidence_type, "bio_analysis")
        self.assertEqual(artifact.to_dict()["source_tool"], "scanpy")

    def test_artifact_cannot_carry_claim_state(self):
        payload = json.loads((FIXTURES / "bio_artifact.json").read_text(encoding="utf-8"))
        payload["claim_status"] = "accepted"
        with self.assertRaises(BioContractError):
            BioArtifact.from_dict(payload)

    def test_missing_audit_ref_is_rejected(self):
        payload = json.loads((FIXTURES / "bio_artifact.json").read_text(encoding="utf-8"))
        payload["audit_trace_ref"] = ""
        with self.assertRaises(BioContractError):
            BioArtifact.from_dict(payload)

    def test_failure_envelope(self):
        failure = BioFailure(
            code="oom",
            message="memory limit exceeded",
            retryable=True,
            audit_trace_ref="artifact://bio/run/audit",
        )
        self.assertEqual(failure.to_dict()["code"], "oom")
        self.assertTrue(failure.to_dict()["retryable"])

    def test_invalid_failure_code(self):
        with self.assertRaises(BioContractError):
            BioFailure(code="native_exception", message="x")


if __name__ == "__main__":
    unittest.main()
