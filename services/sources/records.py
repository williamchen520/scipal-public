"""Source-neutral records for heterogeneous literature sources."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from services.papers.article_types import canonical_article_type

FULL_TEXT_LEVELS = {"metadata_only", "abstract", "full_text"}


@dataclass(frozen=True)
class RawDocument:
    source: str
    source_id: str
    content_type: str
    payload: bytes
    schema: str = ""
    source_uri: str = ""
    license: str = ""
    fetched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def raw_hash(self) -> str:
        return hashlib.sha256(self.payload).hexdigest()

    @property
    def raw_id(self) -> str:
        return f"raw_{self.raw_hash[:16]}"

    @property
    def source_key(self) -> str:
        import hashlib

        value = f"{self.source}:{self.source_id}".encode("utf-8")
        return f"src_{hashlib.sha256(value).hexdigest()[:16]}"


@dataclass
class SourceRecord:
    source: str
    source_id: str
    source_schema: str
    title: str
    abstract: str = ""
    authors: str = ""
    journal: str = ""
    year: int | str | None = None
    doi: str = ""
    pmcid: str = ""
    pmid: str = ""
    article_type_raw: str = ""
    article_type: str = "other"
    license: str = ""
    license_url: str = ""
    full_text_level: str = "metadata_only"
    sections: list[dict[str, Any]] = field(default_factory=list)
    paragraphs: list[dict[str, Any]] = field(default_factory=list)
    references: list[dict[str, Any]] = field(default_factory=list)
    retracted: bool = False
    raw_hash: str = ""
    fetched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    parser_version: str = ""
    schema_version: str = "1"

    def __post_init__(self) -> None:
        if not self.source:
            raise ValueError("source is required")
        if not self.source_id:
            raise ValueError("source_id is required")
        if self.full_text_level not in FULL_TEXT_LEVELS:
            raise ValueError(f"invalid full_text_level: {self.full_text_level}")
        self.article_type = canonical_article_type(self.article_type_raw or self.article_type)
        if not self.raw_hash:
            raise ValueError("raw_hash is required")

    @property
    def evidence_level(self) -> str:
        if self.full_text_level == "full_text":
            return "full_text"
        return self.full_text_level

    def to_row(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "source_id": self.source_id,
            "source_schema": self.source_schema,
            "title": self.title,
            "abstract": self.abstract,
            "authors": self.authors,
            "journal": self.journal,
            "year": int(self.year) if str(self.year or "").isdigit() else None,
            "doi": self.doi,
            "pmcid": self.pmcid,
            "pmid": self.pmid,
            "article_type_raw": self.article_type_raw,
            "article_type": self.article_type,
            "license": self.license,
            "license_url": self.license_url,
            "full_text_level": self.full_text_level,
            "retracted": self.retracted,
            "raw_hash": self.raw_hash,
            "parser_version": self.parser_version,
            "schema_version": self.schema_version,
        }
