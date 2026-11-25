"""Render a publication-gated artifact as a citable PDF."""
from __future__ import annotations

import json
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from services.artifacts.identifiers import artifact_doi
from services.artifacts.manifest import get_manifest
from services.artifacts.publication import publication_record
from services.artifacts.store import get as get_payload

FONT = "STSong-Light"


def render_artifact_pdf(artifact_id: str) -> bytes:
    artifact = get_manifest(artifact_id)
    if not artifact:
        raise ValueError("artifact not found")
    publication = publication_record(artifact_id)
    if not publication.get("ok"):
        raise ValueError("publication gate is not PASS")
    raw = get_payload(artifact_id)
    if not raw:
        raise ValueError("artifact payload not found")
    payload = json.loads(raw["content"])
    if not isinstance(payload, dict):
        raise ValueError("artifact payload must be a JSON object")
    if payload.get("kind") != "claim_signoff":
        raise ValueError("PDF export currently supports claim_signoff artifacts only")

    pdfmetrics.registerFont(UnicodeCIDFont(FONT))
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=48, leftMargin=48, topMargin=48, bottomMargin=48)
    styles = getSampleStyleSheet()
    title = ParagraphStyle("title", parent=styles["Title"], fontName=FONT, fontSize=16, leading=22)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontName=FONT, fontSize=10.5, leading=16)
    quote = ParagraphStyle("quote", parent=body, leftIndent=12, textColor="#334155")
    small = ParagraphStyle("small", parent=body, fontSize=8, leading=11, textColor="#475569")

    elements = [
        Paragraph(escape(str(payload.get("title") or "SciPal claim sign-off")), title),
        Spacer(1, 8),
        Paragraph(f"claim_id: {escape(str(payload.get('claim_id') or ''))}", body),
        Spacer(1, 4),
        Paragraph(f"status: {escape(str(payload.get('status') or ''))} · decision: {escape(str(payload.get('decision') or ''))}", body),
        Spacer(1, 12),
        Paragraph(escape(str(payload.get("claim_text") or "")), body),
        Spacer(1, 12),
    ]
    note = str(payload.get("decision_note") or "").strip()
    if note:
        elements += [Paragraph("Decision note", body), Paragraph(escape(note), quote), Spacer(1, 10)]
    evidence = payload.get("evidence") if isinstance(payload.get("evidence"), list) else []
    if evidence:
        elements.append(Paragraph("Evidence", body))
        for item in evidence:
            relation = escape(str(item.get("relation") or ""))
            text = escape(str(item.get("quote") or ""))
            elements.append(Paragraph(f"[{relation}] {text}", quote))
            elements.append(Spacer(1, 4))
    doi = artifact_doi(artifact_id)
    if doi.get("doi"):
        elements += [Spacer(1, 8), Paragraph(f"DOI: {escape(str(doi['doi']))}", body)]
    elements += [
        Spacer(1, 12),
        Paragraph("Publication record", body),
        Paragraph(escape(str(publication.get("citation") or "")), small),
        Paragraph(f"content_hash: {escape(str(publication.get('content_hash') or ''))}", small),
        Paragraph(f"artifact: {escape(artifact_id)}", small),
    ]
    doc.build(elements)
    return buffer.getvalue()
