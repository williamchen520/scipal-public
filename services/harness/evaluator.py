"""Deterministic assertion evaluator (H1). No model calls."""
from __future__ import annotations

from typing import Any

from services.harness.contracts import AssertionResult


def _lookup(payload: Any, path: str) -> Any:
    current = payload
    for part in [item for item in path.split(".") if item]:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def evaluate_one(assertion: dict[str, Any], actual: Any) -> AssertionResult:
    name = str(assertion.get("name") or assertion.get("kind") or "assertion")
    kind = str(assertion.get("kind") or "exact")
    path = str(assertion.get("path") or "")
    observed = _lookup(actual, path) if path else actual
    if kind == "exact":
        expected = assertion.get("expected")
        passed = observed == expected
        return AssertionResult(name, kind, passed, expected, observed, "" if passed else "value mismatch")
    if kind == "range":
        low = assertion.get("min")
        high = assertion.get("max")
        try:
            numeric = float(observed)
            passed = (low is None or numeric >= float(low)) and (high is None or numeric <= float(high))
        except (TypeError, ValueError):
            passed = False
        return AssertionResult(name, kind, passed, {"min": low, "max": high}, observed, "" if passed else "out of range")
    if kind in {"metric_range", "bio_metric_range"}:
        low = assertion.get("min")
        high = assertion.get("max")
        try:
            numeric = float(observed)
            passed = (low is None or numeric >= float(low)) and (high is None or numeric <= float(high))
        except (TypeError, ValueError):
            passed = False
        return AssertionResult(name, kind, passed, {"min": low, "max": high}, observed, "" if passed else "out of range")
    if kind == "artifact_sha256":
        artifact_id = str(assertion.get("artifact_id") or "")
        expected = str(assertion.get("expected") or assertion.get("sha256") or "")
        refs = (actual or {}).get("artifact_refs") if isinstance(actual, dict) else None
        passed = any(
            isinstance(item, dict)
            and str(item.get("artifact_id") or "") == artifact_id
            and str(item.get("sha256") or "") == expected
            for item in (refs or [])
        )
        return AssertionResult(name, kind, passed, expected, refs, "" if passed else "artifact hash mismatch")
    if kind == "artifact_role":
        artifact_id = str(assertion.get("artifact_id") or "")
        expected = str(assertion.get("expected") or assertion.get("role") or "")
        refs = (actual or {}).get("artifact_refs") if isinstance(actual, dict) else None
        passed = any(
            isinstance(item, dict)
            and str(item.get("artifact_id") or "") == artifact_id
            and str(item.get("role") or "") == expected
            for item in (refs or [])
        )
        return AssertionResult(name, kind, passed, expected, refs, "" if passed else "artifact role mismatch")
    if kind == "evidence_source":
        expected = str(assertion.get("expected") or assertion.get("source_kind") or "")
        evidence = _lookup(actual, str(assertion.get("path") or "evidence_refs"))
        passed = any(
            isinstance(item, dict) and str(item.get("source_kind") or "") == expected
            for item in (evidence or [])
        )
        return AssertionResult(name, kind, passed, expected, evidence, "" if passed else "evidence source mismatch")
    if kind == "contains":
        expected = assertion.get("expected")
        try:
            passed = expected in observed
        except TypeError:
            passed = False
        return AssertionResult(name, kind, passed, expected, observed, "" if passed else "not contained")
    return AssertionResult(name, kind, False, assertion.get("expected"), observed, f"unknown assertion kind: {kind}")


def evaluate(assertions: tuple[dict[str, Any], ...] | list[dict[str, Any]], actual: Any) -> tuple[AssertionResult, ...]:
    return tuple(evaluate_one(assertion, actual) for assertion in assertions)
