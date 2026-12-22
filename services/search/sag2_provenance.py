"""Provenance and optional entity-guard validation for SAG2 evidence."""
from __future__ import annotations

from typing import Any, Callable, Mapping, Sequence


def _issue(index: int, code: str, detail: str) -> dict[str, Any]:
    return {"index": index, "code": code, "detail": detail}


def validate_sag2_evidence(
    evidence: Sequence[Mapping[str, Any]],
    *,
    guard_fn: Callable[[str], Mapping[str, Any]] | None = None,
    unknown_ratio_limit: float = 0.05,
) -> dict[str, Any]:
    """Validate citation/provenance fields and optionally run entity guard.

    The guard is optional because it is an external service; when supplied,
    ambiguous aliases or an unknown ratio above the limit are recorded.
    """
    issues: list[dict[str, Any]] = []
    guard_checked = 0
    for index, item in enumerate(evidence):
        if not isinstance(item, Mapping):
            issues.append(_issue(index, "not_mapping", "evidence item is not an object"))
            continue
        paper_id = str(item.get("paper_id") or "").strip()
        para_id = str(item.get("para_id") or "").strip()
        if not paper_id:
            issues.append(_issue(index, "paper_id_missing", "paper_id is required"))
        if not para_id:
            issues.append(_issue(index, "para_id_missing", "para_id is required"))
        if str(item.get("source_kind") or "") != "literature":
            issues.append(_issue(index, "source_kind_invalid", "source_kind must be literature"))
        sentence_ids = [
            str(highlight.get("sentence_id") or "")
            for highlight in item.get("highlight") or []
            if isinstance(highlight, Mapping)
        ]
        sentence_ids = [value for value in sentence_ids if value]
        if not sentence_ids:
            issues.append(_issue(index, "citation_missing", "at least one sentence citation is required"))
        for sentence_id in sentence_ids:
            if paper_id and not sentence_id.startswith(paper_id):
                issues.append(_issue(
                    index, "citation_paper_mismatch",
                    f"sentence_id does not belong to paper_id: {sentence_id}",
                ))
        sag2 = item.get("sag2")
        if not isinstance(sag2, Mapping):
            issues.append(_issue(index, "sag2_provenance_missing", "sag2 block is required"))
        else:
            try:
                round_value = int(sag2.get("round") or 0)
            except (TypeError, ValueError):
                round_value = -1
            if round_value < 0:
                issues.append(_issue(index, "sag2_round_invalid", "sag2.round must be >= 0"))
            expanded_from = list(sag2.get("expanded_from") or [])
            activated_terms = list(sag2.get("activated_terms") or [])
            if round_value > 0 and not expanded_from:
                issues.append(_issue(
                    index, "expanded_from_missing",
                    "expanded evidence must record expanded_from",
                ))
            if round_value > 0 and not activated_terms:
                issues.append(_issue(
                    index, "activated_terms_missing",
                    "expanded evidence must record activated_terms",
                ))
        if guard_fn is not None and str(item.get("text") or "").strip():
            guard_checked += 1
            try:
                guard = dict(guard_fn(str(item.get("text") or "")) or {})
            except Exception as exc:  # noqa: BLE001 - guard errors are reportable
                issues.append(_issue(index, "guard_error", str(exc)[:200]))
                continue
            ambiguous = guard.get("ambiguous")
            ambiguous_count = (
                len(ambiguous) if isinstance(ambiguous, (list, tuple, set))
                else int(ambiguous or 0)
            )
            if ambiguous_count:
                issues.append(_issue(index, "entity_ambiguous", f"ambiguous entity count={ambiguous_count}"))
            try:
                unknown_ratio = float(guard.get("unknown_ratio") or 0.0)
            except (TypeError, ValueError):
                unknown_ratio = 0.0
            if unknown_ratio > float(unknown_ratio_limit):
                issues.append(_issue(
                    index, "entity_unknown_ratio",
                    f"unknown_ratio={unknown_ratio:.4f} > {unknown_ratio_limit:.4f}",
                ))
    return {
        "checked": len(evidence),
        "ok": not issues,
        "issues": issues,
        "guard_checked": guard_checked,
    }
