"""Registered source adapters and dedupe entry points."""

from __future__ import annotations

from .crossref_json import CrossrefJSONAdapter
from .dedupe import choose_primaries, choose_primary, group_by_work
from .gate import GateResult, evaluate
from .html_schema import PublisherHTMLAdapter
from .pdf_adapter import PDFAdapter
from .pmc_jats import PMCJatsAdapter
from .pubmed_xml import PubMedXMLAdapter
from .quarantine import QuarantineStore

ADAPTERS = {
    adapter.source: adapter
    for adapter in (
        PMCJatsAdapter(),
        PubMedXMLAdapter(),
        CrossrefJSONAdapter(),
        PublisherHTMLAdapter(),
        PDFAdapter(),
    )
}

gate_record = evaluate
quarantine_store = QuarantineStore

__all__ = [
    "ADAPTERS",
    "GateResult",
    "choose_primaries",
    "choose_primary",
    "gate_record",
    "group_by_work",
    "quarantine_store",
]
