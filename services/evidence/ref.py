"""Canonical evidence reference shared by claim and proposal adapters.

M3a is an adapter layer only: it does not change the persisted JSON or its hash.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class EvidenceRef:
    source_kind: str
    document_id: str
    node_id: str = ""
    quote: str = ""
    anchor: dict[str, Any] = field(default_factory=dict)
    section_path: tuple[str, ...] = ()
    source_marker: dict[str, Any] = field(default_factory=dict)
    relation: str = ""
    strength: float | None = None
    tree_hash: str = ""

    @classmethod
    def from_claim_row(cls, row: dict[str, Any]) -> "EvidenceRef":
        source_kind = str(row.get("source_type") or "literature")
        computed = row.get("computed_json") or {}
        if isinstance(computed, str):
            try:
                computed = json.loads(computed)
            except ValueError:
                computed = {}
        if not isinstance(computed, dict):
            computed = {}
        anchor = computed if source_kind == "computed" else dict(row.get("anchor") or {})
        return cls(
            source_kind=source_kind,
            document_id=str(
                computed.get("artifact_id") if source_kind == "computed"
                else row.get("paper_id") or ""
            ),
            node_id=str(
                computed.get("metric") if source_kind == "computed"
                else row.get("node_id") or ""
            ),
            quote=str(row.get("quote") or ""),
            anchor=anchor,
            section_path=tuple(str(item) for item in (row.get("section_path") or [])),
            source_marker=dict(row.get("source_marker") or {}),
            relation=str(row.get("relation") or ""),
            strength=_optional_float(row.get("strength")),
        )

    @classmethod
    def from_tree(cls, tree: Any) -> "EvidenceRef":
        if not isinstance(tree, dict):
            raise ValueError("evidence_tree must be a JSON object")
        kind = str(tree.get("source_kind") or "")
        if kind not in {"literature", "code", "computed"}:
            raise ValueError("evidence_tree.source_kind must be literature, code or computed")
        document_id = str(tree.get("document_id") or "").strip()
        if not document_id:
            raise ValueError("evidence_tree.document_id is required")
        anchor = tree.get("anchor")
        if not isinstance(anchor, dict):
            raise ValueError("evidence_tree.anchor must be an object")
        if kind == "literature" and not {"char_start", "char_end"}.issubset(anchor):
            raise ValueError("literature anchor requires char_start/char_end")
        if kind == "code" and not {"file_path", "line_start", "line_end"}.issubset(anchor):
            raise ValueError("code anchor requires file_path/line_start/line_end")
        if kind == "computed" and not {"run_id", "artifact_id", "metric", "value"}.issubset(anchor):
            raise ValueError("computed anchor requires run_id/artifact_id/metric/value")
        return cls(
            source_kind=kind,
            document_id=document_id,
            node_id=str(tree.get("node_id") or ""),
            quote=str(tree.get("quote") or ""),
            anchor=dict(anchor),
            section_path=tuple(str(item) for item in (tree.get("section_path") or [])),
            source_marker=dict(tree.get("source_marker") or {}),
            relation=str(tree.get("relation") or ""),
            strength=_optional_float(tree.get("strength")),
            tree_hash=str(tree.get("tree_hash") or ""),
        )

    def to_tree(self) -> dict[str, Any]:
        return {
            "source_kind": self.source_kind,
            "document_id": self.document_id,
            "node_id": self.node_id,
            "quote": self.quote,
            "anchor": dict(self.anchor),
            "section_path": list(self.section_path),
            "source_marker": dict(self.source_marker),
            "relation": self.relation,
            "strength": self.strength,
            "tree_hash": self.tree_hash,
        }


def _optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def from_claim_rows(rows: list[dict[str, Any]]) -> list[EvidenceRef]:
    return [EvidenceRef.from_claim_row(row) for row in rows]
