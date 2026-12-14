"""Publisher HTML / schema.org JSON-LD adapter."""

from __future__ import annotations

import json
import re

from lxml import html as lxml_html

from .base import SourceAdapter
from .records import RawDocument, SourceRecord

_ARTICLE_TYPES = {"ScholarlyArticle", "MedicalScholarlyArticle", "Article", "Review"}


def _meta(doc, name: str) -> str:
    values = doc.xpath(f"//meta[@name='{name}']/@content")
    return values[0].strip() if values else ""


def _json_ld(doc) -> dict:
    for script in doc.xpath("//script[@type='application/ld+json']/text()"):
        try:
            data = json.loads(script)
        except json.JSONDecodeError:
            continue
        nodes = (data.get("@graph") if isinstance(data, dict) else data) or ([data] if isinstance(data, dict) else [])
        for node in nodes if isinstance(nodes, list) else [nodes]:
            if isinstance(node, dict) and str(node.get("@type")) in _ARTICLE_TYPES:
                return node
    return {}


class PublisherHTMLAdapter(SourceAdapter):
    source = "publisher"
    schema = "html"

    def fetch(self, query: str, limit: int = 20) -> list[RawDocument]:
        raise NotImplementedError("Publisher discovery is wired in Phase 4 watch")

    def parse(self, raw: RawDocument) -> SourceRecord:
        doc = lxml_html.fromstring(raw.payload)
        data = _json_ld(doc)
        title = str(data.get("headline") or data.get("name") or _meta(doc, "citation_title"))
        doi = str(data.get("identifier") or _meta(doc, "citation_doi"))
        if doi.lower().startswith("https://doi.org/"):
            doi = doi.split("doi.org/", 1)[1]
        authors = []
        for author in data.get("author") or []:
            if isinstance(author, dict):
                name = author.get("name") or " ".join(
                    part for part in (author.get("givenName"), author.get("familyName")) if part
                )
                if name:
                    authors.append(str(name))
        if not authors:
            authors = doc.xpath("//meta[@name='citation_author']/@content")
        journal = str(data.get("isPartOf", {}).get("name") if isinstance(data.get("isPartOf"), dict) else "")
        journal = journal or _meta(doc, "citation_journal_title")
        date = str(data.get("datePublished") or _meta(doc, "citation_publication_date"))
        year = date[:4] if date[:4].isdigit() else ""
        body = doc.xpath("//article") or doc.xpath("//main") or doc.xpath("//body")
        text = " ".join(body[0].text_content().split()) if body else ""
        paragraphs = [
            {"text": part.strip(), "section_l1": ""}
            for part in re.split(r"\n\s*\n", body[0].text_content() if body else "")
            if len(part.strip()) > 80
        ]
        license_url = ""
        for link in doc.xpath("//link[@rel='license']/@href"):
            license_url = str(link)
            break
        level = "full_text" if len(text) >= 1000 else ("abstract" if text else "metadata_only")
        return SourceRecord(
            source=self.source,
            source_id=doi or raw.source_id,
            source_schema=self.schema,
            title=title,
            abstract=str(data.get("description") or _meta(doc, "description")),
            authors="; ".join(str(a) for a in authors),
            journal=journal,
            year=year,
            doi=doi,
            article_type_raw=str(data.get("@type") or _meta(doc, "citation_article_type")),
            license=license_url,
            full_text_level=level,
            paragraphs=paragraphs,
            raw_hash=raw.raw_hash,
            fetched_at=raw.fetched_at,
            parser_version="publisher-html-1",
        )
