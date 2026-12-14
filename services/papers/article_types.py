"""Canonical article-type mapping for JATS / legacy paper_type values."""

from __future__ import annotations

CANONICAL_TYPES = {
    "research": "research",
    "review": "review",
    "systematic_review": "systematic_review",
    "abstract": "abstract",
    "editorial": "editorial",
    "letter": "letter",
    "correction": "correction",
    "retraction": "retraction",
    "case_report": "case_report",
    "brief_report": "brief_report",
    "commentary": "commentary",
    "discussion": "discussion",
    "meeting_report": "meeting_report",
    "reply": "reply",
    "obituary": "obituary",
    "other": "other",
    "journal_article": "journal_article",
    "conference": "conference",
}

_JATS = {
    "research-article": "research",
    "journal-article": "research",
    "proceedings-article": "research",
    "posted-content": "other",
    "review-article": "review",
    "systematic-review": "systematic_review",
    "abstract": "abstract",
    "editorial": "editorial",
    "letter": "letter",
    "correction": "correction",
    "erratum": "correction",
    "retraction": "retraction",
    "case-report": "case_report",
    "brief-report": "brief_report",
    "article-commentary": "commentary",
    "discussion": "discussion",
    "meeting-report": "meeting_report",
    "reply": "reply",
    "obituary": "obituary",
    "other": "other",
}

_LEGACY = {
    "J": "journal_article",
    "R": "review",
    "C": "conference",
    "M": "other",
    "D": "other",
}

# These are metadata / opinion, not evidence for a review.
EXCLUDED_TYPES = {
    "correction",
    "retraction",
    "editorial",
    "letter",
    "commentary",
    "obituary",
    "reply",
}


def canonical_article_type(raw: str | None) -> str:
    value = (raw or "").strip()
    if not value:
        return "other"
    if value in _LEGACY:
        return _LEGACY[value]
    normalized = value.lower().replace("_", "-")
    return _JATS.get(normalized, CANONICAL_TYPES.get(normalized, "other"))


LOW_EVIDENCE_TYPES = {"case_report", "brief_report"}


def is_evidence_type(raw: str | None) -> bool:
    return canonical_article_type(raw) not in EXCLUDED_TYPES


def is_low_evidence_type(raw: str | None) -> bool:
    return canonical_article_type(raw) in LOW_EVIDENCE_TYPES
