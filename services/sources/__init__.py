"""Multi-source ingestion: raw payload -> SourceRecord -> canonical corpus."""

from .base import SourceAdapter
from .records import RawDocument, SourceRecord

__all__ = ["RawDocument", "SourceAdapter", "SourceRecord"]
