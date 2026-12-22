"""Adapter between SAG2 candidates and SciPal literature evidence JSON."""
from __future__ import annotations

from typing import Any, Callable, Mapping, Sequence

from services.search.sag2_expansion import (
    Sag2Candidate,
    Sag2Config,
    Sag2Result,
    expand_candidates,
)


def _score(item: Mapping[str, Any]) -> float:
    for value in (
        item.get("score"),
        item.get("rank"),
        max(
            (
                float(highlight.get("score") or 0.0)
                for highlight in item.get("highlight") or []
                if isinstance(highlight, Mapping)
            ),
            default=0.0,
        ),
    ):
        try:
            if value is not None:
                return float(value)
        except (TypeError, ValueError):
            continue
    return 0.0


def _sentence_ids(item: Mapping[str, Any]) -> list[str]:
    found: list[str] = []
    for highlight in item.get("highlight") or []:
        if not isinstance(highlight, Mapping):
            continue
        sentence_id = str(highlight.get("sentence_id") or "")
        if sentence_id and sentence_id not in found:
            found.append(sentence_id)
    for detail in item.get("paragraph_details") or []:
        if not isinstance(detail, Mapping):
            continue
        for sentence_id in detail.get("sentence_ids") or []:
            value = str(sentence_id)
            if value and value not in found:
                found.append(value)
    return found


def candidate_from_evidence(item: Mapping[str, Any]) -> Sag2Candidate:
    para_id = str(item.get("para_id") or "")
    sentence_ids = _sentence_ids(item)
    if not para_id and sentence_ids:
        para_id = sentence_ids[0]
    return Sag2Candidate(
        id=para_id,
        text=str(item.get("text") or ""),
        score=_score(item),
        metadata={
            "source_kind": "literature",
            "paper_id": str(item.get("paper_id") or ""),
            "para_id": para_id,
            "sentence_ids": sentence_ids,
            "section_path": list(item.get("section_path") or []),
        },
    )


def evidence_from_candidate(candidate: Sag2Candidate) -> dict[str, Any]:
    metadata = dict(candidate.metadata)
    sentence_ids = list(metadata.get("sentence_ids") or [])
    para_id = str(metadata.get("para_id") or candidate.id)
    return {
        "paper_id": str(metadata.get("paper_id") or ""),
        "para_id": para_id,
        "source_kind": "literature",
        "section_path": list(metadata.get("section_path") or []),
        "text": candidate.text,
        "highlight": [
            {"sentence_id": sentence_id, "score": candidate.score}
            for sentence_id in sentence_ids
        ],
        "paragraph_details": [{
            "para_id": para_id,
            "sentence_ids": sentence_ids,
            "text": candidate.text,
        }],
        "sag2": {
            "round": int(metadata.get("round") or 0),
            "expanded_from": list(metadata.get("expanded_from") or []),
            "activated_terms": list(metadata.get("activated_terms") or []),
        },
    }


def candidates_from_evidence(
    items: Sequence[Mapping[str, Any]],
) -> list[Sag2Candidate]:
    return [candidate_from_evidence(item) for item in items]


def evidence_from_candidates(
    candidates: Sequence[Sag2Candidate],
) -> list[dict[str, Any]]:
    return [evidence_from_candidate(candidate) for candidate in candidates]


def expand_literature(
    query: str,
    initial_evidence: Sequence[Mapping[str, Any]],
    search_fn: Callable[[str, int], Sequence[Mapping[str, Any]]],
    *,
    config: Sag2Config | None = None,
    score_fn: Callable[[str, list[str], list[Sag2Candidate]], Mapping[str, float]] | None = None,
) -> tuple[Sag2Result, list[dict[str, Any]]]:
    """Run the bounded expansion over literature evidence JSON.

    ``search_fn(query, top_k)`` must return existing evidence JSON items. The
    adapter sends ``query + activated terms`` for each expansion round and
    preserves paper/paragraph/sentence provenance in the returned evidence.
    """
    initial = candidates_from_evidence(initial_evidence)
    result = expand_candidates(
        query,
        initial,
        lambda base_query, terms, top_k: candidates_from_evidence(
            search_fn(" ".join([base_query, *terms]).strip(), top_k)
        ),
        config=config,
        score_fn=score_fn,
    )
    return result, evidence_from_candidates(result.candidates)
