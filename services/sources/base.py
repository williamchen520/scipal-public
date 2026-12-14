"""Adapter contract for heterogeneous online literature sources."""

from __future__ import annotations

from typing import Protocol

from .records import RawDocument, SourceRecord


class SourceAdapter(Protocol):
    source: str
    schema: str

    def fetch(self, query: str, limit: int = 20) -> list[RawDocument]:
        """Discover candidates and return their raw payloads."""
        ...

    def parse(self, raw: RawDocument) -> SourceRecord:
        """Parse one immutable payload into a canonical SourceRecord."""
        ...
