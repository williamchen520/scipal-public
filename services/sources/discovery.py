"""Online discovery: fetch candidates, parse, dedupe, gate."""

from __future__ import annotations

from dataclasses import dataclass

from .dedupe import choose_primaries
from .gate import GateResult, evaluate
from .records import RawDocument, SourceRecord
from .registry import ADAPTERS


@dataclass
class DiscoveryItem:
    raw: RawDocument
    record: SourceRecord
    gate: GateResult


def discover(
    query: str,
    *,
    sources: tuple[str, ...] = ("pubmed", "crossref"),
    limit: int = 10,
) -> list[DiscoveryItem]:
    seen: list[tuple[RawDocument, SourceRecord]] = []
    for source in sources:
        adapter = ADAPTERS.get(source)
        if adapter is None:
            raise ValueError(f"unknown source: {source}")
        for raw in adapter.fetch(query, limit=limit):
            seen.append((raw, adapter.parse(raw)))
    by_id = {record.source_id: (raw, record) for raw, record in seen}
    primaries = choose_primaries([record for _, record in seen])
    return [
        DiscoveryItem(raw=by_id[record.source_id][0], record=record, gate=evaluate(record))
        for record in primaries
        if record.source_id in by_id
    ]
