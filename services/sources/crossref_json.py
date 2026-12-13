"""Crossref JSON adapter."""

from __future__ import annotations

import json
import re

from .base import SourceAdapter
from .records import RawDocument, SourceRecord


def _first(value):
    if isinstance(value, list):
        return value[0] if value else ""
    return value or ""


def _year(item: dict) -> str:
    for key in ("published-print", "published-online", "issued", "created"):
        parts = (item.get(key) or {}).get("date-parts") or []
        if parts and parts[0]:
            return str(parts[0][0])
    return ""


class CrossrefJSONAdapter(SourceAdapter):
    source = "crossref"
    schema = "crossref-json"

    def fetch(self, query: str, limit: int = 20) -> list[RawDocument]:
        raise NotImplementedError("Crossref discovery is wired in Phase 4 watch")

    def parse(self, raw: RawDocument) -> SourceRecord:
        payload = json.loads(raw.payload.decode("utf-8"))
        message = payload.get("message", payload)
        items = message.get("items") if isinstance(message, dict) else None
        item = items[0] if items else message
        if not isinstance(item, dict):
            raise ValueError("no Crossref item")
        doi = str(item.get("DOI") or "")
        title = _first(item.get("title"))
        abstract = re.sub(r"<[^>]+>", " ", str(item.get("abstract") or ""))
        abstract = re.sub(r"\s+", " ", abstract).strip()
        authors = []
        for author in item.get("author") or []:
            name = " ".join(
                part for part in (author.get("given"), author.get("family")) if part
            )
            if name:
                authors.append(name)
        licenses = item.get("license") or []
        license_url = (licenses[0].get("URL") if licenses else "") or ""
        return SourceRecord(
            source=self.source,
            source_id=doi or raw.source_id,
            source_schema=self.schema,
            title=title,
            abstract=abstract,
            authors="; ".join(authors),
            journal=_first(item.get("container-title")),
            year=_year(item),
            doi=doi,
            article_type_raw=str(item.get("type") or ""),
            license=license_url,
            full_text_level="abstract" if abstract else "metadata_only",
            raw_hash=raw.raw_hash,
            fetched_at=raw.fetched_at,
            parser_version="crossref-json-1",
        )
