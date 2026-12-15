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
    computed = {
        "run_id": str(run.get("run_id") or ""),
        "artifact_id": artifact_id,
        "metric": metric,
        "value": metrics[metric],
    }
    for key in ("threshold", "unit", "comparator", "method", "locator", "derived_from"):
        if key in payload:
            computed[key] = payload[key]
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
        return pg_write.add_computed_evidence(
            claim_id,
            computed,
            relation,
            rationale=str(payload.get("rationale") or ""),
            strength=float(payload.get("strength") or 0.5),
            actor=actor,
            corpus_snapshot_id=str(payload.get("corpus_snapshot_id") or ""),
        )
    except (ValueError, TypeError) as exc:
        raise BioEvidenceError(str(exc), "claim_evidence_failed") from exc
