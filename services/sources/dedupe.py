"""Cross-source identity grouping and primary-source selection."""

from __future__ import annotations

from collections import defaultdict

from .records import SourceRecord

_SOURCE_RANK = {"pmc": 0, "europepmc": 1, "pubmed": 2, "crossref": 3, "publisher": 4, "pdf": 5}
_LEVEL_RANK = {"full_text": 0, "abstract": 1, "metadata_only": 2}


def identifiers(record: SourceRecord) -> set[str]:
    values = set()
    doi = (record.doi or "").strip().lower()
    if doi:
        values.add(f"doi:{doi}")
    if record.pmcid:
        values.add(f"pmcid:{record.pmcid.upper()}")
    if record.pmid:
        values.add(f"pmid:{record.pmid}")
    return values


def group_by_work(records: list[SourceRecord]) -> list[list[SourceRecord]]:
    groups: list[list[SourceRecord]] = []
    for record in records:
        ids = identifiers(record)
        merged = [group for group in groups if ids & _group_ids(group)]
        if not merged:
            groups.append([record])
            continue
        target = merged[0]
        target.append(record)
        for extra in merged[1:]:
            target.extend(extra)
            groups.remove(extra)
    return groups


def _group_ids(group: list[SourceRecord]) -> set[str]:
    values: set[str] = set()
    for record in group:
        values |= identifiers(record)
    return values


def primary_rank(record: SourceRecord) -> tuple[int, int, int]:
    return (
        _LEVEL_RANK.get(record.full_text_level, 9),
        _SOURCE_RANK.get(record.source, 9),
        0 if record.license else 1,
    )


def choose_primary(records: list[SourceRecord]) -> SourceRecord:
    if not records:
        raise ValueError("records is empty")
    return min(records, key=primary_rank)


def choose_primaries(records: list[SourceRecord]) -> list[SourceRecord]:
    return [choose_primary(group) for group in group_by_work(records)]
