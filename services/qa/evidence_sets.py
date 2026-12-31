"""Register and resolve server-issued verification evidence snapshots."""

from __future__ import annotations

import uuid
from typing import Any, Dict, Iterable, List, Optional

from services.db import evidence_set_store


def _normalize(evidence: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for index, item in enumerate(evidence or [], 1):
        if not isinstance(item, dict):
            continue
        evidence_id = str(item.get("evidence_id") or f"P{index}")
        paragraphs = [
            str(paragraph)
            for paragraph in (item.get("paragraphs") or [])
        ]
        text = item.get("text")
        if not text:
            text = " ".join(paragraphs)
        items.append(
            {
                "evidence_id": evidence_id,
                "text": str(text or ""),
                "paragraphs": paragraphs,
            }
        )
    return items


def register_evidence_set(evidence: Iterable[Dict[str, Any]]) -> Optional[str]:
    items = _normalize(evidence)
    if not items:
        return None
    set_id = "evset_" + uuid.uuid4().hex
    evidence_set_store.save(set_id, items)
    return set_id


def get_evidence_set(set_id: str) -> Optional[List[Dict[str, Any]]]:
    return evidence_set_store.load(set_id)


def reset() -> None:
    evidence_set_store.reset()
