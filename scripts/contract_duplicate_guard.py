#!/usr/bin/env python3
"""P3 exact contract duplicate guard.

Blocks only deterministic contract fingerprint collisions. Semantic similarity
stays advisory and is not evaluated here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "docs" / "capabilities" / "manifest.yaml"


def fingerprint(contract: dict[str, Any]) -> str:
    raw = json.dumps(contract, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def collisions(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    seen: dict[str, list[str]] = {}
    for cap in manifest.get("capabilities", []):
        if cap.get("status") != "active":
            continue
        contract = cap.get("contract")
        if not isinstance(contract, dict):
            continue
        seen.setdefault(fingerprint(contract), []).append(str(cap.get("id") or ""))
    return [
        {"fingerprint": digest, "capabilities": ids}
        for digest, ids in seen.items()
        if len(ids) > 1
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        manifest = yaml.safe_load(args.manifest.read_text(encoding="utf-8")) or {}
        found = collisions(manifest)
    except Exception as exc:  # noqa: BLE001
        print(f"CONTRACT_DUPLICATE_ERROR: {exc}", file=sys.stderr)
        return 2
    result = {"ok": not found, "collisions": found}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"contract_collisions={len(found)}")
        for item in found:
            print(f"BLOCK {item['fingerprint'][:12]} -> {', '.join(item['capabilities'])}")
    return 0 if not found else 1


if __name__ == "__main__":
    raise SystemExit(main())
