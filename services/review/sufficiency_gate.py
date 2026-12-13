"""Refuse low-support reviews instead of publishing weak prose."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class SufficiencyResult:
    ok: bool
    reasons: list[str]


def evaluate(stats: dict) -> SufficiencyResult:
    min_pass = float(os.environ.get("SCIPAL_REVIEW_MIN_PASS_RATE", "0.35"))
    min_verified = int(os.environ.get("SCIPAL_REVIEW_MIN_VERIFIED", "3"))
    pass_rate = float(stats.get("pass_rate") or 0.0)
    verified = int(stats.get("verified") or 0)
    reasons = []
    if verified < min_verified:
        reasons.append(f"verified_sentences={verified} < {min_verified}")
    if pass_rate < min_pass:
        reasons.append(f"pass_rate={pass_rate:.3f} < {min_pass:.3f}")
    return SufficiencyResult(ok=not reasons, reasons=reasons)


def precheck(cards, min_cards: int = 3, max_low_ratio: float = 0.6) -> SufficiencyResult:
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
    if low >= 2 and low / total > max_low_ratio:
        return SufficiencyResult(False, [f"low_evidence_ratio={low}/{total}"])
    return SufficiencyResult(True, [])
