"""PubMed XML adapter (PubmedArticleSet)."""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from xml.etree import ElementTree as ET

from .base import SourceAdapter
from .records import RawDocument, SourceRecord

_REVIEW_TYPES = {"review", "systematic review", "meta-analysis"}
_EXCLUDED = {"editorial", "comment", "letter", "retraction of publication", "published erratum"}


def _text(elem: ET.Element | None) -> str:
    if elem is None:
        return ""
    return re.sub(r"\s+", " ", "".join(elem.itertext())).strip()


def _pubmed_type(publication_types: list[str]) -> str:
    lowered = {value.lower() for value in publication_types}
    if lowered & _REVIEW_TYPES:
        return "systematic-review" if "systematic review" in lowered else "review-article"
    if lowered & _EXCLUDED:
        return "editorial" if "editorial" in lowered else "correction"
    if "case reports" in lowered:
        return "case-report"
    return "research-article"


class PubMedXMLAdapter(SourceAdapter):
    source = "pubmed"
    schema = "pubmed-xml"

    def fetch(self, query: str, limit: int = 20) -> list[RawDocument]:
        limit = max(1, min(int(limit), 50))
        search = urllib.parse.urlencode(
            {"db": "pubmed", "term": query, "retmax": limit, "retmode": "json"}
        )
        request = urllib.request.Request(
            f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?{search}",
            headers={"User-Agent": "SciPal-Source/1.0"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            ids = json.loads(response.read().decode("utf-8")).get("esearchresult", {}).get("idlist", [])
        raws = []
        for pmid in ids:
            fetch = urllib.parse.urlencode(
                {"db": "pubmed", "id": pmid, "retmode": "xml"}
            )
            request = urllib.request.Request(
                f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?{fetch}",
                headers={"User-Agent": "SciPal-Source/1.0"},
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = response.read()
            raws.append(
                RawDocument(self.source, pmid, "application/xml", payload, self.schema, source_uri=f"pubmed:{pmid}")
            )
        return raws

    def parse(self, raw: RawDocument) -> SourceRecord:
        root = ET.fromstring(raw.payload.decode("utf-8"))
        article = root.find(".//PubmedArticle")
        if article is None:
            raise ValueError("no PubmedArticle element")
        citation = article.find(".//MedlineCitation")
        pmid = _text(citation.find("PMID")) if citation is not None else ""
        art = article.find(".//Article")
        title = _text(art.find("ArticleTitle")) if art is not None else ""
        abstract_parts = [
            _text(node) for node in article.findall(".//Abstract/AbstractText") if _text(node)
        ]
        abstract = " ".join(abstract_parts)
        authors = []
        for author in article.findall(".//AuthorList/Author"):
            name = " ".join(
                part for part in (_text(author.find("ForeName")), _text(author.find("LastName"))) if part
            )
            if name:
                authors.append(name)
        journal = _text(article.find(".//Journal/Title"))
        year = _text(article.find(".//JournalIssue/PubDate/Year"))
        doi = ""
        for article_id in article.findall(".//ArticleIdList/ArticleId"):
            if (article_id.get("IdType") or "").lower() == "doi":
                doi = _text(article_id)
                break
        pub_types = [_text(node) for node in article.findall(".//PublicationTypeList/PublicationType")]
        full_text_level = "abstract" if abstract else "metadata_only"
        return SourceRecord(
            source=self.source,
            source_id=pmid or doi or raw.source_id,
            source_schema=self.schema,
            title=title,
            abstract=abstract,
            authors="; ".join(authors),
            journal=journal,
            year=year,
            doi=doi,
            pmid=pmid,
            article_type_raw="; ".join(pub_types),
            full_text_level=full_text_level,
            raw_hash=raw.raw_hash,
            fetched_at=raw.fetched_at,
            parser_version="pubmed-xml-1",
        )
