"""Build a knowledge-base bundle from a publication-gated artifact.

Canonical JSON plus a derived Markdown note. PDF/DOCX are deliberately excluded.
"""
from __future__ import annotations

import json
import zipfile
from io import BytesIO

from services.artifacts.identifiers import artifact_doi
from services.artifacts.manifest import get_manifest, list_revisions
from services.artifacts.publication import publication_record
from services.artifacts.renditions import render_markdown
from services.artifacts.store import get as get_payload


def build_kb_bundle(artifact_id: str) -> bytes:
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

    markdown = render_markdown(artifact_id)
    doi = artifact_doi(artifact_id)
    frontmatter = (
        "---\n"
        f"scipal_artifact_id: {artifact_id}\n"
        f"scipal_claim_id: {payload.get('claim_id', '')}\n"
        f"scipal_content_hash: {publication.get('content_hash', '')}\n"
        f"scipal_publication_gate: pass\n"
        f"scipal_doi: {doi.get('doi', '')}\n"
        "---\n\n"
    )
    canonical = {
        "schema_version": 1,
        "manifest": artifact,
        "payload": payload,
        "publication": publication,
        "identifiers": doi,
        "revisions": list_revisions(artifact_id),
    }
    readme = (
        "# SciPal KB bundle\n\n"
        "`artifact.json` is canonical. `artifact.md` is a human-readable derived note.\n"
        "Do not edit artifact.md as the source of truth. PDF/DOCX are not included.\n"
    )
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("artifact.json", json.dumps(canonical, ensure_ascii=False, indent=2, default=str))
        archive.writestr("artifact.md", frontmatter + markdown)
        citation = str(publication.get("citation") or "")
        if doi.get("doi"):
            citation += f"\nDOI: {doi['doi']}\nDOI URL: {doi['doi_url']}"
        archive.writestr("citation.txt", citation + "\n")
        archive.writestr("README.md", readme)
    return buffer.getvalue()
