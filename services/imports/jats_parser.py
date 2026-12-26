"""JATS XML parser used by the paper lane and pipeline adapter."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as ET

def _text(node: ET.Element | None) -> str:
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def _first(node: ET.Element, name: str) -> ET.Element | None:
    for child in node.iter():
        if child.tag.rsplit("}", 1)[-1] == name:
            return child
    return None


def parse_jats(path: Path) -> dict[str, Any]:
    root = ET.parse(path).getroot()
    sections = []
    for index, sec in enumerate(root.iter()):
        if sec.tag.rsplit("}", 1)[-1] != "sec":
            continue
        title = _text(_first(sec, "title"))
        paragraphs = [
            _text(p)
            for p in sec.iter()
            if p.tag.rsplit("}", 1)[-1] == "p" and _text(p)
        ]
        sections.append(
            {
                "section_id": sec.get("id") or f"sec_{index:03d}",
                "sec_type": sec.get("sec-type") or "",
                "title": title,
                "paragraphs": paragraphs,
            }
        )
    doi = ""
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] == "article-id" and node.get("pub-id-type") == "doi":
            doi = _text(node)
            break
    year = ""
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] == "pub-date":
            year_node = _first(node, "year")
            if year_node is not None and _text(year_node):
                year = _text(year_node)
                break
    if not doi:
        doi = _text(_first(root, "doi"))
    if not year:
        year = _text(_first(root, "year"))
    abstract_node = _first(root, "abstract")
    return {
        "source_kind": "jats",
        "content_hash": hashlib.sha256(path.read_bytes()).hexdigest(),
        "article_type": root.get("article-type") or "",
        "title": _text(_first(root, "article-title")),
        "journal": _text(_first(root, "journal-title")),
        "doi": doi,
        "year": year,
        "volume": _text(_first(root, "volume")),
        "issue": _text(_first(root, "issue")),
        "pages": "-".join(
            part for part in (_text(_first(root, "fpage")), _text(_first(root, "lpage"))) if part
        ),
        "abstract": _text(abstract_node),
        "authors": [
            _text(node)
            for node in root.iter()
            if node.tag.rsplit("}", 1)[-1] == "contrib" and _text(node)
        ],
        "sections": sections,
    }
