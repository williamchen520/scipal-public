"""Paper-library semantics for imports."""

from __future__ import annotations

PAPER_LIBRARY_ID = "lib_papers"
LEGACY_LIBRARY_IDS = {"", "lib_default", "lib_scipal_self"}


def resolve_library_id(value: str) -> str:
    """Map legacy placeholders to the canonical paper library."""
    text = (value or "").strip()
    if text in LEGACY_LIBRARY_IDS:
        return PAPER_LIBRARY_ID
    return text
