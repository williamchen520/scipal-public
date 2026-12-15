"""B8b: bridge run metrics/artifacts to existing computed claim evidence."""
from __future__ import annotations

import json
from typing import Any

from services.claims import pg_write

RELATIONS = {"supports", "opposes", "neutral"}


class BioEvidenceError(ValueError):
    def __init__(self, message: str, code: str = "bio_evidence_error") -> None:
        super().__init__(message)
        self.code = code


def _json(value: Any, fallback: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            return parsed
        except ValueError:
            pass
    return fallback


def build_computed_from_run(run: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    metric = str(payload.get("metric") or "").strip()
    if not metric:
        raise BioEvidenceError("metric is required", "metric_required")
    metrics = _json(run.get("metrics_json"), {})
    if not isinstance(metrics, dict) or metric not in metrics:
        raise BioEvidenceError("metric not found in run metrics", "metric_not_found")
    refs = _json(run.get("artifact_refs"), [])
    artifact_id = str(payload.get("artifact_id") or "").strip()
    if not artifact_id:
        if isinstance(refs, list):
            for item in refs:
                if isinstance(item, dict) and str(item.get("artifact_id") or "").strip():
                    artifact_id = str(item["artifact_id"])
                    break
    if not artifact_id:
        raise BioEvidenceError("artifact_id is required for computed evidence", "artifact_required")
    artifact_sha256 = ""
    if isinstance(refs, list):
        for item in refs:
            if isinstance(item, dict) and str(item.get("artifact_id") or "") == artifact_id:
                artifact_sha256 = str(item.get("sha256") or "")
                break
    planned = _json(run.get("planned_json"), {})
    tool_contract = planned.get("tool_contract") if isinstance(planned, dict) else {}
    if not isinstance(tool_contract, dict):
        tool_contract = {}
    computed = {
        "run_id": str(run.get("run_id") or ""),
        "artifact_id": artifact_id,
        "artifact_sha256": artifact_sha256,
        "metric": metric,
        "value": metrics[metric],
        "tool_id": str(run.get("tool_id") or ""),
        "tool_version": str(run.get("tool_version") or ""),
        "code_digest": str(run.get("code_digest") or ""),
        "plan_hash": str(run.get("plan_hash") or ""),
        "validation_id": str(run.get("validation_id") or ""),
        "validation_tier": str(run.get("validation_tier") or ""),
        "sampling_manifest_id": str(run.get("sampling_manifest_id") or ""),
        "site_id": str(run.get("site_id") or ""),
        "code_derivation_id": str(run.get("code_derivation_id") or ""),
        "workflow_contract_hash": str(run.get("workflow_contract_hash") or ""),
        "contract_id": str(tool_contract.get("contract_id") or ""),
        "contract_hash": str(tool_contract.get("contract_hash") or ""),
    }
    for key in ("threshold", "unit", "comparator", "method", "locator", "derived_from"):
        if key in payload:
            computed[key] = payload[key]
    for key in ("literature_refs", "guideline_refs"):
        if key in payload:
            value = payload[key]
            if not isinstance(value, list):
                raise BioEvidenceError(f"{key} must be a list", "invalid_evidence_refs")
            computed[key] = value
    return computed


def attach_computed_from_run(
    claim_id: str,
    run: dict[str, Any],
    payload: dict[str, Any],
    *,
    actor: str = "human",
) -> dict[str, Any]:
    claim_id = str(claim_id or "").strip()
    if not claim_id:
        raise BioEvidenceError("claim_id is required", "claim_required")
    relation = str(payload.get("relation") or "supports")
    if relation not in RELATIONS:
        raise BioEvidenceError("invalid relation", "invalid_relation")
    computed = build_computed_from_run(run, payload)
    try:
        claim = pg_write.add_computed_evidence(
            claim_id,
            computed,
            relation,
            rationale=str(payload.get("rationale") or ""),
            strength=float(payload.get("strength") or 0.5),
            actor=actor,
            corpus_snapshot_id=str(payload.get("corpus_snapshot_id") or ""),
        )
        for ref in (payload.get("literature_refs") or []) + (payload.get("guideline_refs") or []):
            if not isinstance(ref, dict):
                raise ValueError("literature/guideline ref must be an object")
            sentence_id = str(ref.get("sentence_id") or ref.get("node_id") or "").strip()
            if not sentence_id:
                raise ValueError("literature/guideline ref requires sentence_id")
            claim = pg_write.add_evidence(
                claim_id, sentence_id, str(ref.get("relation") or relation),
                rationale=str(ref.get("rationale") or payload.get("rationale") or ""),
                strength=float(ref.get("strength") or payload.get("strength") or 0.5),
                actor=actor,
                corpus_snapshot_id=str(ref.get("corpus_snapshot_id") or payload.get("corpus_snapshot_id") or ""),
            )
        return claim
    except (ValueError, TypeError) as exc:
        raise BioEvidenceError(str(exc), "claim_evidence_failed") from exc
