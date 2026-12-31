"""Watch storage errors."""

from __future__ import annotations


class WatchStoreError(RuntimeError):
    """Watch is PostgreSQL-only and its store is unavailable."""
