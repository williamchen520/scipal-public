#!/usr/bin/env python3
"""Export hypothesis evidence with excluded-claim disclosure.

The JSON is the formal export payload. With --artifact it is also written to
the independent artifact store and linked from a manifest.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.artifacts.manifest import content_hash, create_manifest, set_storage_ref
from services.artifacts.store import put as put_payload
from services.hypothesis.evidence import hypothesis_evidence


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--out", default="")
    parser.add_argument("--artifact", action="store_true")
    parser.add_argument("--owner", default="local")
    args = parser.parse_args()

    evidence = hypothesis_evidence(args.id)
    payload = {
        "schema_version": 1,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        **evidence,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n"

    if args.out:
        path = Path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(path)
    else:
        print(text, end="")

    if args.artifact:
        digest = content_hash(text)
        manifest = create_manifest(
            artifact_class="other",
            content_hash=digest,
            storage_mode="classified",
            visibility="private",
            state="draft",
            scope="working",
            source_claim_ids=[c["claim_id"] for c in evidence.get("claims", [])],
            owner_id=args.owner,
        )
        put_payload(manifest["artifact_id"], text, "application/json")
        manifest = set_storage_ref(
            manifest["artifact_id"], f"artifact://{manifest['artifact_id']}"
        )
        print(json.dumps(
            {
                "artifact_id": manifest["artifact_id"],
                "storage_ref": manifest["storage_ref"],
                "content_hash": manifest["content_hash"],
            },
            ensure_ascii=False,
        ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
