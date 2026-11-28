"""S1 metadata normalization.

Pure functions: no database writes, no abstract/body modification.
"""
from __future__ import annotations

import re
from typing import Any

DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", re.I)
DOI_VALUE = re.compile(r"^10\.\d{4,9}/\S+$")


def normalize_doi(value: Any) -> str:
    text = str(value or "").strip()
    text = DOI_PREFIX.sub("", text).strip()
    return text.rstrip(".,;").lower()


def normalize_year(value: Any) -> int | None:
    text = str(value or "").strip()
    match = re.search(r"(19|20)\d{2}", text)
    if not match:
        return None
    year = int(match.group(0))
    return year if 1900 <= year <= 2100 else None


def normalize_authors(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        parts = [str(item).strip() for item in value]
    else:
        parts = [part.strip() for part in str(value or "").split(";")]
    seen = set()
    cleaned = []
    for part in parts:
        part = re.sub(r"\s+", " ", part).strip(" ,;")
        if not part:
            continue
        key = part.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(part)
    return "; ".join(cleaned)


def normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def normalize_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    title = normalize_text(payload.get("title"))
    doi = normalize_doi(payload.get("doi"))
    journal = normalize_text(payload.get("journal"))
    year = normalize_year(payload.get("year"))
    authors = normalize_authors(payload.get("authors"))
    errors: list[str] = []
    warnings: list[str] = []
    if not title:
        errors.append("metadata: title missing")
    if not doi:
        warnings.append("metadata: doi missing")
    elif not DOI_VALUE.match(doi):
        errors.append(f"metadata: malformed DOI {doi!r}")
    if not journal:
        warnings.append("metadata: journal missing")
    if year is None:
        warnings.append("metadata: year missing or invalid")
    if not authors:
        warnings.append("metadata: authors missing")
    return {
        "title": title,
        "doi": doi,
        "journal": journal,
        "year": year,
        "authors": authors,
        "volume": normalize_text(payload.get("volume")),
        "issue": normalize_text(payload.get("issue")),
        "pages": normalize_text(payload.get("pages")),
        "metadata_errors": errors,
        "metadata_warnings": warnings,
    }
