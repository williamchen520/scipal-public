"""Bounded SAG2-style lexical expansion for literature retrieval.

This is an experiment module. It has no production default and does not
replace the existing BM25, vector or hybrid channels.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable, Mapping, Sequence

_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9_-]{2,}")
_STOPWORDS = {
    "and", "are", "but", "can", "does", "for", "from", "has", "have",
    "how", "into", "not", "that", "the", "their", "they", "this", "was",
    "were", "what", "when", "where", "which", "who", "why", "with",
    "using", "used", "study", "results", "paper", "patients", "between",
}


@dataclass(frozen=True)
class Sag2Config:
    initial_pool: int = 100
    protected_top: int = 5
    seed_count: int = 10
    activated_terms: int = 20
    rounds: int = 2
    final_pool: int = 100

    def validate(self) -> None:
        values = {
            "initial_pool": self.initial_pool,
            "protected_top": self.protected_top,
            "seed_count": self.seed_count,
            "activated_terms": self.activated_terms,
            "rounds": self.rounds,
            "final_pool": self.final_pool,
        }
        for name, value in values.items():
            if int(value) < 0:
                raise ValueError(f"{name} must be non-negative")
        if self.initial_pool < 1:
            raise ValueError("initial_pool must be positive")
        if self.protected_top > self.initial_pool:
            raise ValueError("protected_top cannot exceed initial_pool")
        if self.protected_top > self.final_pool:
            raise ValueError("protected_top cannot exceed final_pool")


@dataclass(frozen=True)
class Sag2Candidate:
    id: str
    text: str
    score: float = 0.0
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass
class Sag2Result:
    candidates: list[Sag2Candidate]
    rounds_used: int
    activated_terms: list[list[str]]
    protected_ids: list[str]
    provenance: dict[str, dict[str, Any]]


def extract_terms(
    texts: Iterable[str],
    query: str,
    limit: int,
) -> list[str]:
    query_terms = {token.lower() for token in _TOKEN.findall(query)}
    counts: Counter[str] = Counter()
    for text in texts:
        for token in _TOKEN.findall(str(text or "")):
            lowered = token.lower()
            if lowered in _STOPWORDS or lowered in query_terms:
                continue
            counts[lowered] += 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [term for term, _ in ranked[:max(0, int(limit))]]


def _coerce_candidate(value: Any) -> Sag2Candidate:
    if isinstance(value, Sag2Candidate):
        return value
    if isinstance(value, Mapping):
        return Sag2Candidate(
            id=str(value.get("id") or ""),
            text=str(value.get("text") or ""),
            score=float(value.get("score") or 0.0),
            metadata=dict(value.get("metadata") or {}),
        )
    raise TypeError(f"unsupported candidate: {type(value).__name__}")


def _ranked(
    candidates: Sequence[Sag2Candidate],
    scores: Mapping[str, float],
    protected_ids: set[str],
) -> list[Sag2Candidate]:
    def key(item: Sag2Candidate) -> tuple[int, float, str]:
        return (0 if item.id in protected_ids else 1, -scores.get(item.id, item.score), item.id)

    return sorted(candidates, key=key)


def expand_candidates(
    query: str,
    initial_candidates: Sequence[Any],
    retrieve: Callable[[str, list[str], int], Sequence[Any]],
    *,
    config: Sag2Config | None = None,
    score_fn: Callable[[str, list[str], list[Sag2Candidate]], Mapping[str, float]] | None = None,
    protected_ids: Iterable[str] | None = None,
    term_extractor: Callable[[Iterable[str], str, int], list[str]] = extract_terms,
) -> Sag2Result:
    """Expand a candidate pool with bounded query-time term activation.

    ``retrieve(query, activated_terms, top_k)`` must return candidate mappings
    or ``Sag2Candidate`` values. ``score_fn`` is an optional decision-model
    boundary; when supplied it receives the query, seed texts and candidates.
    """
    config = (config or Sag2Config())
    config.validate()
    initial: list[Sag2Candidate] = []
    seen: set[str] = set()
    for raw in initial_candidates:
        candidate = _coerce_candidate(raw)
        if not candidate.id or candidate.id in seen:
            continue
        seen.add(candidate.id)
        initial.append(candidate)
    initial.sort(key=lambda item: (-item.score, item.id))
    initial = initial[:config.initial_pool]
    protected = set(protected_ids or ())
    protected.update(item.id for item in initial[:config.protected_top])
    protected = {item for item in protected if item in {candidate.id for candidate in initial}}
    by_id = {item.id: item for item in initial}
    provenance: dict[str, dict[str, Any]] = {
        item.id: {"round": 0, "expanded_from": [], "activated_terms": []}
        for item in initial
    }
    scores = {item.id: item.score for item in initial}
    activated_rounds: list[list[str]] = []
    rounds_used = 0

    def apply_scores(context: list[str]) -> None:
        if score_fn is None:
            return
        result = score_fn(query, context, list(by_id.values()))
        for key, value in result.items():
            if key in by_id:
                scores[key] = float(value)

    apply_scores([])
    for round_index in range(1, config.rounds + 1):
        seeds = _ranked(list(by_id.values()), scores, protected)[:config.seed_count]
        if not seeds:
            break
        context = [item.text for item in seeds]
        terms = term_extractor(context, query, config.activated_terms)
        if not terms:
            break
        retrieved = [
            _coerce_candidate(item)
            for item in retrieve(query, terms, config.initial_pool)
        ]
        for candidate in retrieved:
            if not candidate.id:
                continue
            if candidate.id not in by_id:
                metadata = dict(candidate.metadata)
                metadata.update({
                    "round": round_index,
                    "expanded_from": [item.id for item in seeds],
                    "activated_terms": terms,
                })
                by_id[candidate.id] = replace(candidate, metadata=metadata)
                provenance[candidate.id] = {
                    "round": round_index,
                    "expanded_from": [item.id for item in seeds],
                    "activated_terms": terms,
                }
                scores[candidate.id] = candidate.score
            elif candidate.score > scores.get(candidate.id, 0.0):
                scores[candidate.id] = candidate.score
        apply_scores(context)
        activated_rounds.append(terms)
        rounds_used = round_index

    if score_fn is not None:
        final_seeds = _ranked(list(by_id.values()), scores, protected)[:config.seed_count]
        apply_scores([item.text for item in final_seeds])

    ranked = _ranked(list(by_id.values()), scores, protected)
    chosen = [item.id for item in ranked if item.id in protected]
    chosen.extend(item.id for item in ranked if item.id not in chosen)
    chosen = chosen[:config.final_pool]
    final = [replace(by_id[item], score=scores.get(item, 0.0)) for item in chosen]
    return Sag2Result(
        candidates=final,
        rounds_used=rounds_used,
        activated_terms=activated_rounds,
        protected_ids=sorted(protected),
        provenance={item.id: provenance[item.id] for item in final},
    )
