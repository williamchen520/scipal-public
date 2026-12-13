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
