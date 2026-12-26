"""Unified analysis manifest for reproducible formal executions.

The manifest is deliberately separate from the artifact catalog: artifacts
store bytes, while this record captures the execution inputs, tool contract,
parameters and digest chain needed to explain and replay a run.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Iterable

SCHEMA_VERSION = "analysis-manifest/v1"
KEY_ENV = "SCIPAL_ANALYSIS_MANIFEST_KEY"


class AnalysisManifestError(ValueError):
    """Invalid or tampered analysis manifest."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def manifest_hash(manifest: dict[str, Any]) -> str:
    body = {key: value for key, value in manifest.items() if key not in {"manifest_hash", "signature"}}
    return "sha256:" + hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def _signing_key() -> str:
    return os.environ.get(KEY_ENV, "").strip()


def sign_manifest(manifest: dict[str, Any], *, key: str | None = None) -> str:
    secret = key if key is not None else _signing_key()
    if not secret:
        return ""
    digest = hmac.new(secret.encode("utf-8"), manifest_hash(manifest).encode("ascii"), hashlib.sha256).hexdigest()
    return "hmac-sha256:" + digest


def _refs(refs: Iterable[Any]) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    for item in refs or []:
        if isinstance(item, dict):
            value = item
        else:
            value = getattr(item, "__dict__", {})
        result.append({
            "artifact_id": str(value.get("artifact_id") or ""),
            "sha256": str(value.get("sha256") or ""),
            "media_type": str(value.get("media_type") or ""),
            "role": str(value.get("role") or ""),
        })
    return result


def build_analysis_manifest(
    *,
    workspace_id: str,
    run_id: str,
    experiment_id: str = "",
    actor_id: str = "",
    tool_id: str,
    tool_version: str,
    tool_contract_id: str = "",
    tool_contract_hash: str = "",
    code_version: str = "",
    database_versions: dict[str, Any] | None = None,
    parameters: dict[str, Any] | None = None,
    random_seed: Any = None,
    input_artifact_refs: Iterable[Any] = (),
    output_artifact_refs: Iterable[Any] = (),
    code_digest: str = "",
    environment_digest: str = "",
    evidence_digest: str = "",
    image_digest: str = "",
    parameter_set_id: str = "",
    parameter_version: str = "",
    runtime_digest: str = "",
    audit_event_id: str = "",
    skills: Iterable[dict[str, Any]] = (),
) -> dict[str, Any]:
    manifest: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "manifest_id": "am_" + uuid.uuid4().hex[:16],
        "workspace_id": str(workspace_id or ""),
        "run_id": str(run_id or ""),
        "experiment_id": str(experiment_id or ""),
        "actor_id": str(actor_id or ""),
        "created_at": _now(),
        "code_version": str(code_version or tool_version or ""),
        "tool_versions": [{"tool_id": str(tool_id or ""), "tool_version": str(tool_version or "")}],
        "database_versions": dict(database_versions or {}),
        "tool_contract": {
            "contract_id": str(tool_contract_id or ""),
            "contract_hash": str(tool_contract_hash or ""),
        },
        "parameters": dict(parameters or {}),
        "random_seed": random_seed,
        "input_hashes": _refs(input_artifact_refs),
        "artifact_refs": _refs(output_artifact_refs),
        "digests": {
            "code": str(code_digest or ""),
            "environment": str(environment_digest or ""),
            "evidence": str(evidence_digest or ""),
            "image": str(image_digest or ""),
        },
        "environment_snapshot": {
            "runtime_digest": str(runtime_digest or ""),
            "tool_version": str(tool_version or ""),
        },
        "parameter_set": {
            "parameter_set_id": str(parameter_set_id or ""),
            "parameter_version": str(parameter_version or ""),
        },
        "audit_event_id": str(audit_event_id or ""),
        "skills": [dict(item) for item in skills],
    }
    manifest["manifest_hash"] = manifest_hash(manifest)
    manifest["signature"] = sign_manifest(manifest)
    return manifest


def finalize_analysis_manifest(
    manifest: dict[str, Any],
    *,
    output_artifact_refs: Iterable[Any] = (),
    runtime_digest: str = "",
    audit_event_id: str = "",
) -> dict[str, Any]:
    updated = dict(manifest)
    updated["artifact_refs"] = _refs(output_artifact_refs)
    if runtime_digest:
        updated["environment_snapshot"] = {
            **dict(updated.get("environment_snapshot") or {}),
            "runtime_digest": str(runtime_digest),
        }
    if audit_event_id:
        updated["audit_event_id"] = str(audit_event_id)
    updated["manifest_hash"] = manifest_hash(updated)
    updated["signature"] = sign_manifest(updated)
    return updated


def verify_analysis_manifest(manifest: dict[str, Any]) -> bool:
    if not isinstance(manifest, dict):
        return False
    expected = manifest_hash(manifest)
    if not hmac.compare_digest(str(manifest.get("manifest_hash") or ""), expected):
        return False
    signature = str(manifest.get("signature") or "")
    if not signature:
        return True
    key = _signing_key()
    if not key:
        return False
    return hmac.compare_digest(signature, sign_manifest(manifest, key=key))
