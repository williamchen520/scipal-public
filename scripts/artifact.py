#!/usr/bin/env python3
"""Artifact manifest CLI. Writes only with --apply."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.artifacts.manifest import content_hash, create_manifest, get_manifest, list_manifests, promote, set_scope, set_storage_ref
from services.artifacts.store import get as get_payload
from services.artifacts.publication import publication_record
from services.artifacts.store import put as put_payload


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create")
    create.add_argument("--class", dest="artifact_class", required=True, choices=["claim", "assessment", "code", "dataset", "other"])
    create.add_argument("--content", default="")
    create.add_argument("--content-file", default="")
    create.add_argument("--storage-ref", default="")
    create.add_argument("--mode", default="classified", choices=["ephemeral", "private", "classified"])
    create.add_argument("--state", default="draft", choices=["draft", "accepted", "deprecated"])
    create.add_argument("--scope", default="working", choices=["working", "formal"])
    create.add_argument("--owner", default="local")
    create.add_argument("--workspace", default="ws_default")
    create.add_argument("--claim", action="append", default=[])
    create.add_argument("--evidence", action="append", default=[])
    create.add_argument("--environment-hash", default="")
    create.add_argument("--test-status", default="")
    create.add_argument("--license", default="")
    create.add_argument("--store", action="store_true")
    create.add_argument("--media-type", default="application/octet-stream")
    show = sub.add_parser("show")
    show.add_argument("--id", required=True)
    listing = sub.add_parser("list")
    listing.add_argument("--owner", default="")
    listing.add_argument("--state", default="")
    listing.add_argument("--limit", type=int, default=50)
    promote_p = sub.add_parser("promote")
    promote_p.add_argument("--id", required=True)
    promote_p.add_argument("--mode", default="classified", choices=["private", "classified"])
    promote_p.add_argument("--claim", action="append", default=[])
    scope_p = sub.add_parser("set-scope")
    scope_p.add_argument("--id", required=True)
    scope_p.add_argument("--scope", required=True, choices=["working", "formal"])
    scope_p.add_argument("--actor", default="human")
    export_p = sub.add_parser("export")
    export_p.add_argument("--id", required=True)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("--id", required=True)
    fetch.add_argument("--out", default="")
    parser.add_argument("--apply", action="store_true")
    for item in (create, promote_p):
        item.add_argument("--apply", action="store_true", default=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.command == "show":
        print(json.dumps(get_manifest(args.id), ensure_ascii=False, indent=2, default=str))
        return 0
    if args.command == "export":
        print(json.dumps(publication_record(args.id), ensure_ascii=False, indent=2, default=str))
        return 0
    if args.command == "fetch":
        payload = get_payload(args.id)
        if not payload:
            print(json.dumps({"ok": False, "error": "payload not found"}, ensure_ascii=False))
            return 1
        if args.out:
            Path(args.out).write_bytes(payload["content"])
            print(json.dumps({k: v for k, v in payload.items() if k != "content"}, ensure_ascii=False, indent=2, default=str))
        else:
            print(payload["content"].decode("utf-8", errors="replace"))
        return 0
    if args.command == "list":
        print(json.dumps(list_manifests(owner_id=args.owner, state=args.state, limit=args.limit), ensure_ascii=False, indent=2, default=str))
        return 0
    if not args.apply:
        print(json.dumps({"dry_run": True, "command": args.command}, ensure_ascii=False))
        return 0
    if args.command == "set-scope":
        print(json.dumps(set_scope(args.id, args.scope, actor=args.actor), ensure_ascii=False, indent=2, default=str))
        return 0
    if args.command == "create":
        payload = Path(args.content_file).read_bytes() if args.content_file else args.content.encode("utf-8")
        result = create_manifest(
            artifact_class=args.artifact_class,
            content_hash=content_hash(payload),
            storage_mode=args.mode,
            state=args.state,
            scope=args.scope,
            storage_ref=args.storage_ref,
            source_claim_ids=args.claim,
            source_evidence_ids=args.evidence,
            owner_id=args.owner,
            workspace_id=args.workspace,
            environment_hash=args.environment_hash or None,
            test_status=args.test_status or None,
            license=args.license or None,
        )
        if args.store:
            stored = put_payload(result["artifact_id"], payload, args.media_type)
            result = set_storage_ref(result["artifact_id"], f"artifact://{result['artifact_id']}")
            result["payload"] = stored
    else:
        result = promote(args.id, storage_mode=args.mode, source_claim_ids=args.claim)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
