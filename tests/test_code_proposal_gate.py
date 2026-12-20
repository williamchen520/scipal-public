"""Deterministic CodeProposalGate tests."""
from __future__ import annotations

from dataclasses import replace
import unittest

from code_rag.package_profile import PackageProfile
from services.agents.bio_code import CodeProposal
from services.governance.code_proposal_gate import evaluate_code_proposal
from services.runtime.code_attestation import proposal_sha256 as attestation_sha256
from services.runtime.code_attestation import sign_result
from services.runtime.code_parameters import files_code_digest


def _proposal(files=None, citations=("E1",)) -> CodeProposal:
    files = tuple(files or ({"path": "src/a.py", "content": "def run():\n    return 1\n"},))
    return CodeProposal(
        proposal_id="prop_1", task="add run", base_snapshot="snap_1",
        summary="adds run", files=files, citations=tuple(citations),
        evidence_refs=({"id": "E1", "path": "src/a.py"},),
        code_digest=files_code_digest(files),
    )


class CodeProposalGateTest(unittest.TestCase):
    def test_structural_gate_passes_and_marks_pending(self):
        gate = evaluate_code_proposal(
            _proposal(), target_paths=("src/a.py",), expected_snapshot="snap_1",
        )
        self.assertEqual(gate["status"], "passed")
        self.assertTrue(gate["structural"]["ok"])
        self.assertFalse(gate["promotion_ready"])
        self.assertIn("bio_rules_not_evaluated", gate["pending"])

    def test_unsafe_path_and_unknown_citation_fail(self):
        bad = replace(
            _proposal(), files=({"path": "../escape.py", "content": "x"},),
            citations=("E2",),
        )
        bad = replace(bad, code_digest=files_code_digest(bad.files))
        gate = evaluate_code_proposal(bad, target_paths=("src/a.py",))
        self.assertEqual(gate["status"], "failed")
        self.assertTrue(any("unsafe" in item for item in gate["blocking"]))

    def test_bio_rules_profile_failures_block(self):
        gate = evaluate_code_proposal(
            _proposal(),
            profile=PackageProfile(
                package_name="demo", version="", language="python",
            ),
        )
        self.assertEqual(gate["status"], "failed")
        self.assertTrue(any(item.startswith("bio_rules:") for item in gate["blocking"]))

    def test_non_promotable_compatibility_is_a_warning(self):
        gate = evaluate_code_proposal(
            _proposal(), compatibility={"promotable": False, "verdict": "breaking"},
        )
        self.assertEqual(gate["status"], "passed")
        self.assertIn("compatibility_not_promotable", gate["warnings"])
        self.assertFalse(gate["promotion_ready"])

    def test_unsigned_tests_are_not_promotable(self):
        gate = evaluate_code_proposal(
            _proposal(), tests={"passed": True}, golden={"matched": True},
        )
        self.assertFalse(gate["tests"]["attested"])
        self.assertIn("tests_not_attested", gate["warnings"])
        self.assertIn("tests_attestation_required", gate["pending"])
        self.assertFalse(gate["promotion_ready"])

    def test_signed_sandbox_result_is_verified(self):
        files = list(_proposal().files)
        result = {
            "status": "passed", "exit_code": 0, "duration_seconds": 0.1,
            "test_module": "tests.test_core", "image": "scipal-app:latest",
            "network": "none", "workspace": "read-only",
            "provenance": {"proposal_sha256": attestation_sha256(files)},
        }
        result["attestation"] = sign_result(result, "test-secret")
        gate = evaluate_code_proposal(
            _proposal(), tests=result, golden={"matched": True},
            attestation_secret="test-secret",
        )
        self.assertTrue(gate["tests"]["attested"])
        self.assertTrue(gate["tests"]["passed"])
        self.assertNotIn("tests_not_attested", gate["warnings"])


if __name__ == "__main__":
    unittest.main()
