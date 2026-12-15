"""B2: signed SiteRunner job bundle helpers.

The bundle is an envelope around a RunRequest plus site/data references.
Ed25519 signatures bind the exact canonical payload; SiteRunner verifies before
execution. No secret is stored in the bundle.
"""
from __future__ import annotations

import json
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

SIGNATURE_PREFIX = "ed25519:"


class SiteBundleError(ValueError):
    """Invalid signed bundle."""

    def __init__(self, message: str, code: str = "invalid_bundle") -> None:
        super().__init__(message)
        self.code = code


def canonical_payload(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _private_key(value: Any) -> Ed25519PrivateKey:
    if isinstance(value, Ed25519PrivateKey):
        return value
    raw = value if isinstance(value, bytes) else bytes.fromhex(str(value).strip())
    if len(raw) != 32:
        raise SiteBundleError("ed25519 private key must be 32 bytes", "invalid_key")
    return Ed25519PrivateKey.from_private_bytes(raw)


def _public_key(value: Any) -> Ed25519PublicKey:
    if isinstance(value, Ed25519PublicKey):
        return value
    raw = value if isinstance(value, bytes) else bytes.fromhex(str(value).strip())
    if len(raw) != 32:
        raise SiteBundleError("ed25519 public key must be 32 bytes", "invalid_key")
    return Ed25519PublicKey.from_public_bytes(raw)


def generate_keypair() -> tuple[str, str]:
    """Return (private_key_hex, public_key_hex) for deployment/test use."""
    private = Ed25519PrivateKey.generate()
    public = private.public_key()
    return (
        private.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()).hex(),
        public.public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
    )


def sign_bundle(payload: dict[str, Any], private_key: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise SiteBundleError("bundle payload must be an object")
    body = {key: value for key, value in payload.items() if key != "bundle_signature"}
    signature = _private_key(private_key).sign(canonical_payload(body)).hex()
    result = dict(body)
    result["bundle_signature"] = SIGNATURE_PREFIX + signature
    return result


def verify_bundle(bundle: dict[str, Any], public_key: Any) -> dict[str, Any]:
    if not isinstance(bundle, dict):
        raise SiteBundleError("bundle must be an object")
    signature = str(bundle.get("bundle_signature") or "")
    if not signature.startswith(SIGNATURE_PREFIX):
        raise SiteBundleError("bundle signature is missing", "bundle_signature_missing")
    body = {key: value for key, value in bundle.items() if key != "bundle_signature"}
    try:
        _public_key(public_key).verify(bytes.fromhex(signature[len(SIGNATURE_PREFIX):]), canonical_payload(body))
    except (InvalidSignature, ValueError) as exc:
        raise SiteBundleError("bundle signature is invalid", "bundle_signature_invalid") from exc
    return body


def build_bundle(
    *,
    request: Any,
    site_id: str,
    data_assets: list[dict[str, Any]],
    plan_hash: str,
    output_contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "bundle_version": 1,
        "site_id": site_id,
        "workspace_id": request.workspace_id,
        "plan_hash": plan_hash,
        "run_request": request.to_dict(),
        "input_data_assets": data_assets,
        "output_contract": output_contract or {
            "manifest_path": "result.json",
            "upload_policy": "artifact_only",
        },
    }
