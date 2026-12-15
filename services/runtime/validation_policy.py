"""K5: contract-aware validation promotion checks."""

from __future__ import annotations

from typing import Any


class ValidationPolicyError(ValueError):
    def __init__(self, message: str, code: str = "validation_policy_denied") -> None:
        super().__init__(message)
        self.code = code


def check_l3_promotion(record: dict[str, Any], *, code_digest: str, plan_hash: str,
                       sampling_manifest_id: str = "", contract_id: str = "", contract_hash: str = "",
                       tool_id: str = "", tool_version: str = "") -> None:
    if str(record.get("status") or "") != "approved":
        raise ValidationPolicyError("validation record is not approved", "validation_not_approved")
    if str(record.get("tier") or "") != "L2":
        raise ValidationPolicyError("promotion validation must be L2", "promotion_tier_required")
    if str(record.get("code_digest") or "") != str(code_digest or ""):
        raise ValidationPolicyError("validation code_digest mismatch", "validation_code_digest_mismatch")
    if str(record.get("plan_hash") or "") != str(plan_hash or ""):
        raise ValidationPolicyError("validation plan_hash mismatch", "validation_plan_hash_mismatch")
    if sampling_manifest_id and str(record.get("sampling_manifest_id") or "") != str(sampling_manifest_id):
        raise ValidationPolicyError("validation sampling manifest mismatch", "validation_sampling_manifest_mismatch")
    if record.get("tool_id") and tool_id and str(record.get("tool_id") or "") != str(tool_id):
        raise ValidationPolicyError("validation tool_id mismatch", "validation_tool_mismatch")
    if record.get("tool_version") and tool_version and str(record.get("tool_version") or "") != str(tool_version):
        raise ValidationPolicyError("validation tool_version mismatch", "validation_tool_mismatch")
    record_contract_id = str(record.get("contract_id") or "")
    record_contract_hash = str(record.get("contract_hash") or "")
    if record_contract_id or record_contract_hash:
        if not contract_id or not contract_hash:
            raise ValidationPolicyError("run is not bound to the validation contract", "validation_contract_required")
        if record_contract_id != str(contract_id) or record_contract_hash != str(contract_hash):
            raise ValidationPolicyError("validation contract mismatch", "validation_contract_mismatch")
