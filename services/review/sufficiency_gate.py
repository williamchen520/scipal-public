"""Refuse low-support reviews instead of publishing weak prose."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SufficiencyResult:
    ok: bool
    reasons: list[str]


def evaluate(stats: dict) -> SufficiencyResult:
    min_pass = float(os.environ.get("SCIPAL_REVIEW_MIN_PASS_RATE", "0.27"))
    min_verified = int(os.environ.get("SCIPAL_REVIEW_MIN_VERIFIED", "3"))
    pass_rate = float(stats.get("pass_rate") or 0.0)
    verified = int(stats.get("verified") or 0)
    reasons = []
    if verified < min_verified:
        reasons.append(f"verified_sentences={verified} < {min_verified}")
    if pass_rate < min_pass:
        reasons.append(f"pass_rate={pass_rate:.3f} < {min_pass:.3f}")
    return SufficiencyResult(ok=not reasons, reasons=reasons)


_TERM = re.compile(r"[A-Za-z0-9]+")


def _terms(text: str) -> set[str]:
    return {token.lower() for token in _TERM.findall(text or "") if len(token) > 2}


def query_coverage(paragraphs, query: str) -> tuple[float, float]:
    if not paragraphs:
        return 0.0, 0.0
    wanted = _terms(query)
    if not wanted:
        return 1.0, 1.0
    values = [len(wanted & _terms(str(p.get("text") or ""))) / len(wanted) for p in paragraphs]
    return max(values), sum(values) / len(values)


def precheck(
    cards,
    min_cards: int = 3,
    max_low_ratio: float = 0.6,
    paragraphs=None,
    query: str = "",
) -> SufficiencyResult:
    """Cheap gate before outline/writing; avoids LLM calls for thin corpora."""
    from services.papers.article_types import is_low_evidence_type

    total = len(cards)
    if total < min_cards:
        return SufficiencyResult(False, [f"evidence_cards={total} < {min_cards}"])
    low = sum(
        1
        for card in cards
        if is_low_evidence_type(getattr(card, "paper_type", ""))
        or getattr(card, "paper_type", "") == "abstract"
    )
    reasons = []
    if low >= 2 and low / total > max_low_ratio:
        reasons.append(f"low_evidence_ratio={low}/{total}")
    papers = {getattr(card, "paper_id", "") for card in cards} - {""}
    if len(papers) < 2:
        reasons.append(f"paper_coverage={len(papers)}")
    case_like = sum(
        1
        for card in cards
        if getattr(card, "paper_type", "") in {"case_report", "meeting_report"}
    )
    if total >= 3 and case_like / total > 0.5:
        reasons.append(f"case_like_ratio={case_like}/{total}")
    if paragraphs is not None:
        best, mean = query_coverage(paragraphs, query)
        if best < 0.1:
            reasons.append(f"query_coverage_max={best:.2f}")
        elif mean < 0.04:
            reasons.append(f"query_coverage_mean={mean:.2f}")
    return SufficiencyResult(not reasons, reasons)
