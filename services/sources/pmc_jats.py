"""PMC/JATS adapter: raw XML -> SourceRecord."""

from __future__ import annotations

from pathlib import Path

from build_db.jats_parser import parse_jats

from services.sources.base import SourceAdapter
from .records import RawDocument, SourceRecord


class PMCJatsAdapter(SourceAdapter):
    source = "pmc"
    schema = "jats"

    def fetch(self, query: str, limit: int = 20) -> list[RawDocument]:
        raise NotImplementedError("PMC discovery adapter is Phase 2")

    def load_file(self, path: str | Path) -> tuple[RawDocument, SourceRecord]:
        path = Path(path)
        payload = path.read_bytes()
        raw = RawDocument(
            source=self.source,
            source_id=path.stem,
            content_type="application/xml",
            payload=payload,
            schema=self.schema,
            source_uri=str(path),
        )
        return raw, self.parse(raw)

    def parse(self, raw: RawDocument) -> SourceRecord:
        data = parse_jats(raw.payload.decode("utf-8"))
        meta = data.get("metadata") or {}
        paragraphs = data.get("paragraphs") or []
        abstract = meta.get("abstract") or ""
        if paragraphs:
            level = "full_text"
        elif abstract:
            level = "abstract"
        else:
            level = "metadata_only"
        return SourceRecord(
            source=self.source,
            source_id=raw.source_id,
            source_schema=self.schema,
            title=meta.get("title") or raw.source_id,
            abstract=abstract,
            authors="; ".join(meta.get("authors") or []),
            journal=meta.get("journal") or "",
            year=meta.get("year"),
            doi=meta.get("doi") or "",
            pmcid=raw.source_id,
            article_type_raw=meta.get("article_type") or "",
            license=meta.get("license") or "",
            license_url=meta.get("license_url") or "",
            full_text_level=level,
            sections=data.get("sections") or [],
            paragraphs=paragraphs,
            references=data.get("references") or [],
            raw_hash=raw.raw_hash,
            fetched_at=raw.fetched_at,
            parser_version="jats-parser-1",
        )
