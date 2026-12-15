"""K5: contract-aware promotion policy."""

from __future__ import annotations

import json
import unittest

from services.runtime.bio_validation import run_contract_identity
from services.runtime.validation_policy import ValidationPolicyError, check_l3_promotion


RECORD = {
    "status": "approved", "tier": "L2", "code_digest": "code_1", "plan_hash": "plan_1",
    "sampling_manifest_id": "sm_1", "contract_id": "tc_1", "contract_hash": "sha256:abc",
}


class ValidationContractTest(unittest.TestCase):
    def test_l3_promotion_checks_contract_and_sampling(self):
        check_l3_promotion(RECORD, code_digest="code_1", plan_hash="plan_1",
                           sampling_manifest_id="sm_1", contract_id="tc_1", contract_hash="sha256:abc")
        with self.assertRaises(ValidationPolicyError) as ctx:
            check_l3_promotion(RECORD, code_digest="code_1", plan_hash="plan_1",
                               sampling_manifest_id="sm_1", contract_id="tc_1", contract_hash="sha256:other")
        self.assertEqual(ctx.exception.code, "validation_contract_mismatch")
        with self.assertRaises(ValidationPolicyError) as ctx:
            check_l3_promotion(RECORD, code_digest="code_1", plan_hash="plan_1",
                               sampling_manifest_id="sm_other", contract_id="tc_1", contract_hash="sha256:abc")
        self.assertEqual(ctx.exception.code, "validation_sampling_manifest_mismatch")
        with self.assertRaises(ValidationPolicyError) as ctx:
            check_l3_promotion(RECORD, code_digest="code_1", plan_hash="plan_1",
                               sampling_manifest_id="sm_1", contract_id="", contract_hash="")
        self.assertEqual(ctx.exception.code, "validation_contract_required")

    def test_contract_identity_is_read_from_run_planned_json(self):
        run = {"planned_json": json.dumps({"tool_contract": {"contract_id": "tc_1", "contract_hash": "sha256:abc"}})}
        self.assertEqual(run_contract_identity(run), ("tc_1", "sha256:abc"))
        self.assertEqual(run_contract_identity({"planned_json": "{}"}), ("", ""))

    def test_l3_promotion_checks_tool_identity(self):
        record = dict(RECORD, tool_id="scanpy", tool_version="1.12.6")
        check_l3_promotion(record, code_digest="code_1", plan_hash="plan_1", sampling_manifest_id="sm_1",
                           contract_id="tc_1", contract_hash="sha256:abc", tool_id="scanpy", tool_version="1.12.6")
        with self.assertRaises(ValidationPolicyError) as ctx:
            check_l3_promotion(record, code_digest="code_1", plan_hash="plan_1", sampling_manifest_id="sm_1",
                               contract_id="tc_1", contract_hash="sha256:abc", tool_id="scanpy", tool_version="1.0.0")
        self.assertEqual(ctx.exception.code, "validation_tool_mismatch")


if __name__ == "__main__":
    unittest.main()
