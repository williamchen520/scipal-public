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


def canonical_materialization_result(
    result: dict[str, Any],
    *,
    patch_hash: str,
) -> str:
    """Canonical signed payload for one H5 sandbox validation result."""
    dependencies = result.get("dependencies")
    if not isinstance(dependencies, dict):
        dependencies = {}
    installed = dependencies.get("installed")
    if not isinstance(installed, dict):
        installed = {}
    entrypoint = result.get("entrypoint")
    if not isinstance(entrypoint, dict):
        entrypoint = {}
    tests = result.get("tests")
    if not isinstance(tests, dict):
        tests = {}
    artifacts = result.get("artifacts")
    if not isinstance(artifacts, list):
        artifacts = []
    payload = {
        "schema": "scipal.materialization_attestation.v1",
        "patch_hash": str(patch_hash or ""),
        "bundle_id": str(result.get("bundle_id") or ""),
        "bundle_hash": str(result.get("bundle_hash") or ""),
        "status": str(result.get("status") or ""),
        "failure_code": str(result.get("failure_code") or ""),
        "image": str(result.get("image") or ""),
        "image_id": str(result.get("image_id") or ""),
        "dependencies": {
            "status": str(dependencies.get("status") or ""),
            "checked": sorted(str(item) for item in (dependencies.get("checked") or [])),
            "installed": {
                str(key): str(value)
                for key, value in sorted(installed.items())
            },
            "missing": sorted(str(item) for item in (dependencies.get("missing") or [])),
        },
        "entrypoint": {
            "status": str(entrypoint.get("status") or ""),
            "failure_code": str(entrypoint.get("failure_code") or ""),
            "exit_code": entrypoint.get("exit_code"),
            "executed": bool(entrypoint.get("executed")),
        },
        "tests": {
            "status": str(tests.get("status") or ""),
            "failure_code": str(tests.get("failure_code") or ""),
            "exit_code": tests.get("exit_code"),
            "executed": bool(tests.get("executed")),
            "targets": sorted(str(item) for item in (tests.get("targets") or [])),
        },
        "artifacts": sorted(
            (
                {
                    "path": str(item.get("path") or ""),
                    "sha256": str(item.get("sha256") or ""),
                    "size": item.get("size"),
                }
                for item in artifacts
                if isinstance(item, dict)
            ),
            key=lambda item: (item["path"], item["sha256"]),
        ),
    }
    return canonical_dumps(payload)


def materialization_result_sha256(
    result: dict[str, Any],
    *,
    patch_hash: str,
) -> str:
    return hashlib.sha256(
        canonical_materialization_result(result, patch_hash=patch_hash).encode("utf-8")
    ).hexdigest()


def sign_materialization_result(
    result: dict[str, Any],
    *,
    patch_hash: str,
    secret: str,
    key_id: str = "",
) -> dict[str, str]:
    if not secret:
        raise ValueError("attestation secret is required")
    canonical = canonical_materialization_result(result, patch_hash=patch_hash)
    signature = hmac.new(
        secret.encode("utf-8"),
        canonical.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return {
        "alg": ATTESTATION_ALG,
        "key_id": key_id or hashlib.sha256(secret.encode("utf-8")).hexdigest()[:8],
        "signature": signature,
        "payload_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    }


def verify_materialization_result(
    result: dict[str, Any],
    *,
    patch_hash: str,
    secret: str,
) -> bool:
    if not secret:
        return False
    attestation = result.get("attestation")
    if not isinstance(attestation, dict):
        return False
    if str(attestation.get("alg") or "") != ATTESTATION_ALG:
        return False
    expected = sign_materialization_result(
        result,
        patch_hash=patch_hash,
        secret=secret,
        key_id=str(attestation.get("key_id") or ""),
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
