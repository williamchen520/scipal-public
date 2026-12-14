"""Bridge source adapters into the legacy watch candidate shape."""

from __future__ import annotations

import logging
from typing import Any

from services.sources import discovery as source_discovery
from services.watch import discovery as watch_discovery

logger = logging.getLogger(__name__)


def _record_to_candidate(record) -> dict[str, Any]:
    return {
        "doi": (record.doi or "").lower(),
        "title": record.title,
        "abstract": record.abstract,
        "journal": record.journal,
        "issn_l": None,
        "published": str(record.year or ""),
        "authors": [record.authors] if record.authors else [],
        "url": "",
        "source": record.source,
        "article_type": getattr(record, "article_type", ""),
        "license": getattr(record, "license", ""),
        "full_text_level": getattr(record, "full_text_level", "abstract"),
    }


def candidates(
    issns: list[str],
    date_from: str,
    date_to: str,
    query: str = "",
    rows: int = 100,
) -> list[dict[str, Any]]:
    """Crossref remains the journal/date source; PubMed adds query discovery."""
    base = watch_discovery.crossref_candidates(
        issns, date_from, date_to, query=query, rows=rows
    )
    if not query:
        return base
    try:
        items = source_discovery.discover(query, sources=("pubmed",), limit=min(rows, 20))
    except Exception as exc:  # noqa: BLE001 - watch must survive a discovery outage
        logger.warning("PubMed discovery skipped: %s", exc)
        return base
    seen = {(item.get("doi") or "").lower() for item in base if item.get("doi")}
    out = list(base)
    from_year = date_from[:4]
    to_year = date_to[:4]
    for item in items:
        record = item.record
        if record.year and str(record.year)[:4].isdigit():
            year = str(record.year)[:4]
            if not (from_year <= year <= to_year):
                continue
        doi = (record.doi or "").lower()
        if doi and doi in seen:
            continue
        if doi:
            seen.add(doi)
        out.append(_record_to_candidate(record))
    return out
