"""Signed sandbox attestation tests."""
from __future__ import annotations

import unittest

from services.runtime.code_attestation import (
    proposal_sha256,
    proposal_sha256_from_patch,
    sign_result,
    verify_result,
)


class CodeAttestationTest(unittest.TestCase):
    def _result(self):
        return {
            "status": "passed",
            "exit_code": 0,
            "duration_seconds": 1.0,
            "test_module": "test_proposal",
            "image": "scipal-app:latest",
            "network": "none",
            "workspace": "read-only",
            "provenance": {"proposal_sha256": "abc"},
        }

    def test_sign_and_verify(self):
        result = self._result()
        result["attestation"] = sign_result(result, "secret")
        self.assertTrue(verify_result(result, "secret"))
        self.assertFalse(verify_result(result, "wrong"))
        self.assertEqual(len(result["attestation"]["payload_sha256"]), 64)

    def test_tampering_invalidates_attestation(self):
        result = self._result()
        result["attestation"] = sign_result(result, "secret")
        result["exit_code"] = 1
        self.assertFalse(verify_result(result, "secret"))

    def test_payload_digest_tampering_invalidates_attestation(self):
        result = self._result()
        result["attestation"] = sign_result(result, "secret")
        result["attestation"]["payload_sha256"] = "0" * 64
        self.assertFalse(verify_result(result, "secret"))

    def test_proposal_digest_matches_patch_bundle(self):
        files = [
            {"path": "b.py", "content": "b = 2\n"},
            {"path": "a.py", "content": "a = 1\n"},
        ]
        patch = '{"files": [{"path": "a.py", "content": "a = 1\\n"}, {"path": "b.py", "content": "b = 2\\n"}]}'
        self.assertEqual(proposal_sha256(files), proposal_sha256_from_patch(patch))


if __name__ == "__main__":
    unittest.main()
