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


def evaluate_watch(record: SourceRecord) -> GateResult:
    """Relaxed gate for monitoring; abstracts/case reports are low, not dropped."""
    if not record.title.strip() or not record.source_id.strip():
        return GateResult("reject", ["missing_title_or_source_id"])
    if record.retracted:
        return GateResult("quarantine", ["retracted"])
    if not is_evidence_type(record.article_type):
        return GateResult("quarantine", ["non_evidence_type"])
    reasons = []
    if record.article_type == "case_report":
        reasons.append("case_report")
    if record.full_text_level == "abstract":
        reasons.append("abstract_only")
    if not record.license:
        reasons.append("license_missing")
    return GateResult("accept_low" if reasons else "accept", reasons)


def candidate_record(candidate: dict) -> SourceRecord:
    doi = str(candidate.get("doi") or "").strip()
    return SourceRecord(
        source=str(candidate.get("source") or "crossref"),
        source_id=doi or str(candidate.get("title") or ""),
        source_schema="watch-candidate",
        title=str(candidate.get("title") or ""),
        abstract=str(candidate.get("abstract") or ""),
        journal=str(candidate.get("journal") or ""),
        year=str(candidate.get("published") or "")[:4],
        doi=doi,
        article_type_raw=str(candidate.get("article_type") or ""),
        license=str(candidate.get("license") or ""),
        full_text_level=str(candidate.get("full_text_level") or "abstract"),
        raw_hash=doi or str(candidate.get("title") or ""),
        parser_version="watch-candidate-1",
    )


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
