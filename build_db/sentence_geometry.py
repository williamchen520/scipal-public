"""Sentence geometry: split paragraphs into sentences and give each a bbox.

Sentence bbox strategy (PDF only):

1. normalize the paragraph bbox to top-left origin;
2. ``page.search_for(sentence_text)`` clipped to the paragraph rect;
3. fall back to the paragraph bbox when the text cannot be located
   (scanned PDFs / ligature differences), marking ``bbox_source``.

The paragraph-level bbox comes from Docling provenance (``doc_items[*].prov``)
or from legacy rows. XML papers have no coordinates and are skipped.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "research.db"
SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[\(\"'])")


def split_sentences(text: str) -> List[str]:
    if not text or not text.strip():
        return []
    parts = SENT_RE.split(text.strip())
    return [p.strip() for p in parts if p.strip()]


def parse_bbox(value: Optional[str]) -> Optional[Tuple[float, float, float, float]]:
    if not value:
        return None
    try:
        parts = [float(x) for x in str(value).split(",")]
    except (TypeError, ValueError):
        return None
    if len(parts) != 4:
        return None
    return parts[0], parts[1], parts[2], parts[3]


def bbox_union(boxes: List[Tuple[float, float, float, float]]):
    if not boxes:
        return None
    left = min(b[0] for b in boxes)
    top = min(b[1] for b in boxes)
    right = max(b[2] for b in boxes)
    bottom = max(b[3] for b in boxes)
    return left, top, right, bottom


def to_topleft(
    bbox: Tuple[float, float, float, float], page_height: float
) -> Tuple[float, float, float, float]:
    """Docling uses bottom-left origin; store everything top-left."""
    l, t, r, b = bbox
    if t > b:  # bottom-left origin
        return l, page_height - t, r, page_height - b
    return l, t, r, b


