"""Human-facing renditions of canonical artifact payloads.

Canonical artifact = manifest + JSON payload + revisions.
Markdown/DOCX/PDF are derived renditions; none may be used as arbitration input.
"""
from __future__ import annotations

import json
from io import BytesIO
from xml.sax.saxutils import escape

from docx import Document

from services.artifacts.manifest import get_manifest
from services.artifacts.publication import publication_record
from services.artifacts.store import get as get_payload


def _context(artifact_id: str) -> tuple[dict, dict, dict, dict]:
    artifact = get_manifest(artifact_id)
    if not artifact:
        raise ValueError("artifact not found")
    publication = publication_record(artifact_id)
    if not publication.get("ok"):
        raise ValueError("publication gate is not PASS")
    raw = get_payload(artifact_id)
    if not raw:
        raise ValueError("artifact payload not found")
    try:
        payload = json.loads(raw["content"])
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("artifact payload is not valid JSON") from exc
    if not isinstance(payload, dict):
        raise ValueError("artifact payload must be a JSON object")
    return artifact, publication, raw, payload


def render_markdown(artifact_id: str) -> str:
    artifact, publication, _raw, payload = _context(artifact_id)
    if payload.get("kind") == "claim_signoff":
        title = str(payload.get("title") or "SciPal claim sign-off")
        lines = [
            f"# {title}",
            "",
            f"- claim_id: `{payload.get('claim_id', '')}`",
            f"- status: `{payload.get('status', '')}`",
            f"- decision: `{payload.get('decision', '')}`",
            f"- artifact: `{artifact_id}`",
            "",
            "## Claim",
            "",
            str(payload.get("claim_text") or ""),
            "",
        ]
        note = str(payload.get("decision_note") or "").strip()
        if note:
            lines += ["## Decision note", "", note, ""]
        evidence = payload.get("evidence") if isinstance(payload.get("evidence"), list) else []
        if evidence:
            lines += ["## Evidence", ""]
            for item in evidence:
                relation = str(item.get("relation") or "")
                quote = str(item.get("quote") or "")
                lines.append(f"- **{relation}**: {quote}")
            lines.append("")
        lines += [
            "## Publication",
            "",
            publication.get("citation") or "",
            "",
            f"content_hash: `{publication.get('content_hash', '')}`",
            "",
        ]
        return "\n".join(lines)
    return "# Artifact\n\n```json\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n```\n"


def render_docx(artifact_id: str) -> bytes:
    artifact, publication, _raw, payload = _context(artifact_id)
    document = Document()
    if payload.get("kind") == "claim_signoff":
        document.add_heading(str(payload.get("title") or "SciPal claim sign-off"), level=0)
        document.add_paragraph(f"claim_id: {payload.get('claim_id', '')}")
        document.add_paragraph(f"status: {payload.get('status', '')} · decision: {payload.get('decision', '')}")
        document.add_heading("Claim", level=1)
        document.add_paragraph(str(payload.get("claim_text") or ""))
        note = str(payload.get("decision_note") or "").strip()
        if note:
            document.add_heading("Decision note", level=1)
            document.add_paragraph(note)
        evidence = payload.get("evidence") if isinstance(payload.get("evidence"), list) else []
        if evidence:
            document.add_heading("Evidence", level=1)
            for item in evidence:
                document.add_paragraph(f"[{item.get('relation', '')}] {item.get('quote', '')}")
        document.add_heading("Publication", level=1)
        document.add_paragraph(str(publication.get("citation") or ""))
        document.add_paragraph(f"content_hash: {publication.get('content_hash', '')}")
    else:
        document.add_heading("Artifact", level=0)
        document.add_paragraph(json.dumps(payload, ensure_ascii=False, indent=2))
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()
