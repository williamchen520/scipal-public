"""Multi-source ingestion: raw payload -> SourceRecord -> canonical corpus."""

from .base import SourceAdapter
from .records import RawDocument, SourceRecord
from services.sources.registry import ADAPTERS

__all__ = ["RawDocument", "SourceAdapter", "SourceRecord"]
