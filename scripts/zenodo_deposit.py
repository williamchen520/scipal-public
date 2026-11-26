#!/usr/bin/env python3
"""Create, reserve, or publish a Zenodo DOI for a SciPal artifact.

Defaults to dry-run. Creating a deposit is explicit; publishing requires both
--publish and --confirm-publish. Token is never printed or written to reports.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import requests

from services.artifacts.kb_bundle import build_kb_bundle
from services.artifacts.manifest import append_event, get_manifest
from services.artifacts.pdf import render_artifact_pdf
from services.artifacts.publication import publication_record
from services.claims import pg_read

DEFAULT_API_BASE = "https://zenodo.org/api"
DEFAULT_TOKEN_FILE = Path.home() / ".scipal" / "zenodo.token"


def load_token(path: Path = DEFAULT_TOKEN_FILE) -> str:
    token = os.environ.get("ZENODO_TOKEN", "").strip()
    if token:
        return token
    if path.exists():
        token = path.read_text(encoding="utf-8").strip()
        if token:
            return token
    raise ValueError(f"ZENODO_TOKEN not set and token file missing: {path}")


def build_metadata(artifact: dict[str, Any], claim: dict[str, Any], *, creator: str = "Wei Chen", license_id: str = "cc-by-4.0") -> dict[str, Any]:
    return {
        "title": f"SciPal claim sign-off: {artifact.get('artifact_id', '')}",
        "upload_type": "publication",
        "publication_type": "other",
        "description": (
            f"<p>{claim.get('claim_text', '')}</p>"
            f"<p>Canonical artifact: {artifact.get('artifact_id', '')}<br/>"
            f"Claim: {claim.get('claim_id', '')}<br/>"
            "Evidence audit PASS; publication gate PASS.</p>"
        ),
        "creators": [{"name": creator}],
        "publication_date": "2026-11-26",
        "access_right": "open",
        "license": license_id,
        "language": "zho",
        "keywords": ["SciPal", "claim sign-off", "evidence audit", "RAG"],
        "prereserve_doi": True,
    }


class ZenodoClient:
    def __init__(self, token: str, api_base: str = DEFAULT_API_BASE):
        self.api_base = api_base.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {token}"})

    def create(self, metadata: dict[str, Any]) -> dict[str, Any]:
        response = self.session.post(f"{self.api_base}/deposit/depositions", json={"metadata": metadata}, timeout=60)
        response.raise_for_status()
        return response.json()

    def upload(self, deposit_id: int, filename: str, data: bytes, media_type: str) -> dict[str, Any]:
        response = self.session.post(
            f"{self.api_base}/deposit/depositions/{deposit_id}/files",
            files={"file": (filename, data, media_type)},
            timeout=120,
        )
        response.raise_for_status()
        return response.json()

    def get(self, deposit_id: int) -> dict[str, Any]:
        response = self.session.get(f"{self.api_base}/deposit/depositions/{deposit_id}", timeout=30)
        response.raise_for_status()
        return response.json()

    def publish(self, deposit_id: int) -> dict[str, Any]:
        response = self.session.post(f"{self.api_base}/deposit/depositions/{deposit_id}/actions/publish", timeout=120)
        response.raise_for_status()
        return response.json()

    def new_version(self, deposit_id: int) -> dict[str, Any]:
        response = self.session.post(f"{self.api_base}/deposit/depositions/{deposit_id}/actions/newversion", timeout=60)
        response.raise_for_status()
        latest = response.json().get("links", {}).get("latest_draft")
        if not latest:
            raise ValueError("newversion response has no latest_draft")
        draft = self.session.get(latest, timeout=30)
        draft.raise_for_status()
        return draft.json()

    def update_metadata(self, deposit_id: int, metadata: dict[str, Any]) -> dict[str, Any]:
        response = self.session.put(f"{self.api_base}/deposit/depositions/{deposit_id}", json={"metadata": metadata}, timeout=60)
        response.raise_for_status()
        return response.json()

    def list_files(self, deposit_id: int) -> list[dict[str, Any]]:
        response = self.session.get(f"{self.api_base}/deposit/depositions/{deposit_id}/files", timeout=30)
        response.raise_for_status()
        return response.json()

    def delete_file(self, deposit_id: int, file_id: str) -> None:
        response = self.session.delete(f"{self.api_base}/deposit/depositions/{deposit_id}/files/{file_id}", timeout=30)
        response.raise_for_status()


def _artifact_context(artifact_id: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    artifact = get_manifest(artifact_id)
    if not artifact:
        raise ValueError("artifact not found")
    publication = publication_record(artifact_id)
    if not publication.get("ok"):
        raise ValueError("publication gate is not PASS")
    claim_ids = artifact.get("source_claim_ids") or []
    if not claim_ids:
        raise ValueError("artifact has no source claim")
    claim = pg_read.get_claim(str(claim_ids[0]))
    if not claim:
        raise ValueError("source claim not found")
    return artifact, publication, claim


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact", required=True)
    parser.add_argument("--api-base", default=DEFAULT_API_BASE)
    parser.add_argument("--token-file", default=str(DEFAULT_TOKEN_FILE))
    parser.add_argument("--creator", default="Wei Chen")
    parser.add_argument("--license", default="cc-by-4.0")
    parser.add_argument("--report", default="")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--create", action="store_true")
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--confirm-publish", action="store_true")
    parser.add_argument("--deposit-id", type=int, default=0)
    parser.add_argument("--new-version", type=int, default=0)
    parser.add_argument("--confirm-new-version", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if not (args.dry_run or args.create or args.publish or args.new_version):
        parser.error("choose --dry-run, --create, --new-version, or --publish")

    artifact, publication, claim = _artifact_context(args.artifact)
    metadata = build_metadata(artifact, claim, creator=args.creator, license_id=args.license)
    if args.dry_run:
        print(json.dumps({"artifact": args.artifact, "metadata": metadata, "publication": publication.get("citation")}, ensure_ascii=False, indent=2))
        print("DRY_RUN_OK")
        return 0

    token = load_token(Path(args.token_file))
    client = ZenodoClient(token, args.api_base)
    report_path = Path(args.report) if args.report else Path("reports") / f"zenodo-{args.artifact}.json"

    if args.create:
        if report_path.exists() and not args.force:
            print(f"report exists, refusing to create another deposit: {report_path}")
            return 2
        deposit = client.create(metadata)
        deposit_id = int(deposit["id"])
        doi = (deposit.get("metadata", {}).get("prereserve_doi") or {}).get("doi")
        client.upload(deposit_id, f"{args.artifact}.pdf", render_artifact_pdf(args.artifact), "application/pdf")
        client.upload(deposit_id, f"{args.artifact}-kb.zip", build_kb_bundle(args.artifact), "application/zip")
        detail = {"deposit_id": deposit_id, "doi": doi, "api_base": args.api_base, "artifact_id": args.artifact, "status": "reserved"}
        append_event(args.artifact, "doi_reserved", "human", json.dumps(detail, ensure_ascii=False))
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(detail, ensure_ascii=False, indent=2))
        return 0

    if args.new_version:
        if not args.confirm_new_version:
            print("refusing new version without --confirm-new-version")
            return 2
        source = client.get(args.new_version)
        if not source.get("submitted"):
            print("source deposit is not published")
            return 2
        draft = client.new_version(args.new_version)
        draft_id = int(draft["id"])
        client.update_metadata(draft_id, metadata)
        for item in client.list_files(draft_id):
            client.delete_file(draft_id, str(item["id"]))
        client.upload(draft_id, f"{args.artifact}.pdf", render_artifact_pdf(args.artifact), "application/pdf")
        client.upload(draft_id, f"{args.artifact}-kb.zip", build_kb_bundle(args.artifact), "application/zip")
        detail = {"source_deposit_id": args.new_version, "deposit_id": draft_id, "artifact_id": args.artifact, "status": "version_draft"}
        append_event(args.artifact, "doi_version_reserved", "human", json.dumps(detail, ensure_ascii=False))
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(detail, ensure_ascii=False, indent=2))
        return 0

    if not args.confirm_publish:
        print("refusing publish without --confirm-publish")
        return 2
    if not args.deposit_id:
        print("--deposit-id is required for --publish")
        return 2
    deposit = client.get(args.deposit_id)
    doi = deposit.get("doi") or (deposit.get("metadata", {}).get("prereserve_doi") or {}).get("doi")
    published = client.publish(args.deposit_id)
    detail = {"deposit_id": args.deposit_id, "doi": published.get("doi") or doi, "api_base": args.api_base, "artifact_id": args.artifact, "status": "published"}
    append_event(args.artifact, "doi_published", "human", json.dumps(detail, ensure_ascii=False))
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(detail, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
