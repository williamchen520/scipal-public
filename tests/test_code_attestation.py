"""Signed sandbox attestation tests."""
from __future__ import annotations

import unittest

from services.runtime.code_attestation import (
    materialization_result_sha256,
    proposal_sha256,
    proposal_sha256_from_patch,
    sign_materialization_result,
    sign_result,
    verify_materialization_result,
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

    def test_materialization_signature_binds_patch_and_bundle(self):
        result = {
            "bundle_id": "bundle_abc",
            "bundle_hash": "sha256:" + "a" * 64,
            "status": "passed",
            "failure_code": "",
            "image": "scipal-app:latest",
            "image_id": "sha256:img",
            "dependencies": {
                "status": "passed",
                "checked": ["demo"],
                "installed": {"demo": "1.0"},
                "missing": [],
            },
            "entrypoint": {
                "status": "passed", "failure_code": "", "exit_code": 0,
                "executed": True,
            },
            "tests": {
                "status": "passed", "failure_code": "", "exit_code": 0,
                "executed": True, "targets": ["tests/test_demo.py"],
            },
            "artifacts": [{
                "path": "result.txt", "sha256": "b" * 64, "size": 12,
            }],
        }
        patch_hash = "sha256:" + "c" * 64
        result["attestation"] = sign_materialization_result(
            result, patch_hash=patch_hash, secret="secret"
        )
        self.assertTrue(verify_materialization_result(
            result, patch_hash=patch_hash, secret="secret",
        ))
        self.assertFalse(verify_materialization_result(
            result, patch_hash=patch_hash, secret="wrong",
        ))
        self.assertFalse(verify_materialization_result(
            result, patch_hash="sha256:" + "d" * 64, secret="secret",
        ))
        result["bundle_hash"] = "sha256:" + "e" * 64
        self.assertFalse(verify_materialization_result(
            result, patch_hash=patch_hash, secret="secret",
        ))
        self.assertEqual(len(materialization_result_sha256(
            result, patch_hash=patch_hash,
        )), 64)


if __name__ == "__main__":
    unittest.main()
