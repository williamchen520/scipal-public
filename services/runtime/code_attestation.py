"""Signed sandbox test attestations for code derivations."""
from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any

from services.runtime.canonical_json import dumps as canonical_dumps

ATTESTATION_ALG = "hmac-sha256"
ATTESTATION_SECRET_ENV = "SCIPAL_SANDBOX_ATTESTATION_SECRET"
ATTESTATION_KEY_ID_ENV = "SCIPAL_SANDBOX_ATTESTATION_KEY_ID"


def _provenance(result: dict[str, Any]) -> dict[str, str]:
    provenance = result.get("provenance")
    if not isinstance(provenance, dict):
        provenance = {}
    return {
        "proposal_sha256": str(provenance.get("proposal_sha256") or ""),
        "image": str(provenance.get("image") or ""),
        "image_id": str(provenance.get("image_id") or ""),
        "artifacts_sha256": str(provenance.get("artifacts_sha256") or ""),
    }


def canonical_result(result: dict[str, Any]) -> str:
    payload = {
        "status": str(result.get("status") or ""),
        "exit_code": result.get("exit_code"),
        "duration_seconds": result.get("duration_seconds"),
        "test_module": str(result.get("test_module") or ""),
        "image": str(result.get("image") or ""),
        "network": str(result.get("network") or ""),
        "workspace": str(result.get("workspace") or ""),
        "provenance": _provenance(result),
    }
    for key in ("language", "runner"):
        if result.get(key):
            payload[key] = str(result[key])
    return canonical_dumps(payload)


def canonical_result_sha256(result: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_result(result).encode("utf-8")).hexdigest()


def proposal_sha256(files: list[dict[str, Any]]) -> str:
    canonical = canonical_dumps(sorted(
        (
            {
                "path": str(item.get("path") or ""),
                "content": str(item.get("content") or ""),
            }
            for item in files
        ),
        key=lambda item: item["path"],
    ))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def proposal_sha256_from_patch(patch: str) -> str:
    import json

    data = json.loads(patch)
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, list):
        raise ValueError("code derivation patch is not a proposal bundle")
    return proposal_sha256(files)


def sign_result(
    result: dict[str, Any],
    secret: str,
    *,
    key_id: str = "",
) -> dict[str, str]:
    if not secret:
        raise ValueError("attestation secret is required")
    signature = hmac.new(
        secret.encode("utf-8"),
        canonical_result(result).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return {
        "alg": ATTESTATION_ALG,
        "key_id": key_id or hashlib.sha256(secret.encode("utf-8")).hexdigest()[:8],
        "signature": signature,
        "payload_sha256": canonical_result_sha256(result),
    }


def verify_result(result: dict[str, Any], secret: str) -> bool:
    if not secret:
        return False
    attestation = result.get("attestation")
    if not isinstance(attestation, dict):
        return False
    if str(attestation.get("alg") or "") != ATTESTATION_ALG:
        return False
    expected = sign_result(
        result, secret, key_id=str(attestation.get("key_id") or "")
    )
    if not hmac.compare_digest(
        expected["signature"], str(attestation.get("signature") or "")
    ):
        return False
    payload_digest = str(attestation.get("payload_sha256") or "")
    if payload_digest and not hmac.compare_digest(
        payload_digest, expected["payload_sha256"]
    ):
        return False
    return True


def attestation_secret() -> str:
    return os.environ.get(ATTESTATION_SECRET_ENV, "").strip()


def attestation_key_id() -> str:
    return os.environ.get(ATTESTATION_KEY_ID_ENV, "").strip()
