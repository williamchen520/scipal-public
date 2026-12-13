"""Registered source adapters and dedupe entry points."""

from __future__ import annotations

from .crossref_json import CrossrefJSONAdapter
from .dedupe import choose_primaries, choose_primary, group_by_work
from .pmc_jats import PMCJatsAdapter
from .pubmed_xml import PubMedXMLAdapter

ADAPTERS = {
    adapter.source: adapter
    for adapter in (PMCJatsAdapter(), PubMedXMLAdapter(), CrossrefJSONAdapter())
}

__all__ = [
    "ADAPTERS",
    "choose_primaries",
    "choose_primary",
    "group_by_work",
]
