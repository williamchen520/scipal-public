"""License / retraction / evidence-level gate for incoming sources."""

from __future__ import annotations

from dataclasses import dataclass, field

from services.papers.article_types import is_evidence_type

from .records import SourceRecord

_OA_PREFIXES = ("cc by", "cc-by", "cc0", "public domain", "creative commons attribution")


def is_license_allowed(value: str) -> bool:
    lower = (value or "").strip().lower()
    if not lower:
        return False
    if "nc" in lower or "nd" in lower or "noncommercial" in lower or "noderiv" in lower:
        return False
    return any(lower.startswith(prefix) for prefix in _OA_PREFIXES)


@dataclass
class GateResult:
    decision: str
    reasons: list[str] = field(default_factory=list)


def evaluate(record: SourceRecord) -> GateResult:
    reasons = []
    if not record.title.strip() or not record.source_id.strip():
        return GateResult("reject", ["missing_title_or_source_id"])
    if record.retracted:
        return GateResult("quarantine", ["retracted"])
    if not is_evidence_type(record.article_type):
        return GateResult("quarantine", ["non_evidence_type"])
    if record.full_text_level == "metadata_only":
        return GateResult("quarantine", ["metadata_only"])
    if not record.license:
        return GateResult("quarantine", ["license_missing"])
    if not is_license_allowed(record.license):
        return GateResult("quarantine", ["license_not_allowed"])
    if record.full_text_level == "abstract":
        reasons.append("abstract_only")
    return GateResult("accept", reasons)
