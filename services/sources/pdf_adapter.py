"""PDF adapter: text extraction only, no layout reconstruction."""

from __future__ import annotations

import re

from .base import SourceAdapter
from .records import RawDocument, SourceRecord


class PDFAdapter(SourceAdapter):
    source = "pdf"
    schema = "pdf"

    def fetch(self, query: str, limit: int = 20) -> list[RawDocument]:
        raise NotImplementedError("PDF upload uses the import flow")

    def parse(self, raw: RawDocument) -> SourceRecord:
        import fitz

        document = fitz.open(stream=raw.payload, filetype="pdf")
        try:
            text = "\n".join(page.get_text() for page in document)
        finally:
            document.close()
        text = re.sub(r"[ \t]+", " ", text).strip()
        doi_match = re.search(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", text)
        doi = doi_match.group(0) if doi_match else ""
        paragraphs = [
            {"text": part.strip(), "section_l1": ""}
            for part in re.split(r"\n\s*\n", text)
            if len(part.strip()) > 80
        ]
        first_line = text.splitlines()[0].strip() if text else raw.source_id
        return SourceRecord(
            source=self.source,
            source_id=doi or raw.source_id,
            source_schema=self.schema,
            title=first_line[:300],
            doi=doi,
            full_text_level="full_text" if len(text) >= 500 else "metadata_only",
            paragraphs=paragraphs,
            raw_hash=raw.raw_hash,
            fetched_at=raw.fetched_at,
            parser_version="pdf-text-1",
        )
