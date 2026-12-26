#!/usr/bin/env python3
"""Advisory capability-manifest validator (P1).

Checks that each registered capability has a contract, a real code entrypoint,
and resolvable SDD/test references. It does not block on semantic similarity.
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
ARCH = ROOT / "ARCHITECTURE.json"
STATUSES = {"draft", "active", "deprecated", "refactor"}
CONTRACT_KEYS = ("inputs", "outputs", "side_effects", "invariants")


def load_manifest(path: Path = MANIFEST) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def route_set(arch_path: Path = ARCH) -> set[tuple[str, str]]:
    data = json.loads(arch_path.read_text(encoding="utf-8"))
    routes: set[tuple[str, str]] = set()
    for endpoint in data.get("api", {}).get("endpoints", []):
        for method in endpoint.get("methods", []):
            routes.add((method.upper(), endpoint.get("rule", "")))
    return routes


def fingerprint(contract: dict) -> str:
    raw = json.dumps(contract, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate(manifest: dict, routes: set[tuple[str, str]]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    seen: set[str] = set()
    prints: dict[str, str] = {}
    for index, cap in enumerate(manifest.get("capabilities", [])):
        label = str(cap.get("id") or f"capabilities[{index}]")
        for field in ("id", "name", "status", "summary", "contract", "code"):
            if not cap.get(field):
                errors.append(f"{label}: missing field {field}")
        cid = str(cap.get("id") or "")
        if cid in seen:
            errors.append(f"{label}: duplicate id")
        seen.add(cid)
        if cap.get("status") not in STATUSES:
            errors.append(f"{label}: invalid status {cap.get('status')!r}")
        contract = cap.get("contract") if isinstance(cap.get("contract"), dict) else {}
        for key in CONTRACT_KEYS:
            if key not in contract:
                errors.append(f"{label}: contract missing {key}")
        for key in ("sdd", "tests"):
            for ref in cap.get(key, []) or []:
                if not (ROOT / str(ref)).exists():
                    errors.append(f"{label}: {key} path not found: {ref}")
        if not cap.get("sdd"):
            errors.append(f"{label}: no SDD reference")
        if not cap.get("tests"):
            warnings.append(f"{label}: no test reference")
        falsify = cap.get("falsify") or []
        if not falsify:
            warnings.append(f"{label}: no falsify case")
        for item in falsify:
            if not isinstance(item, dict):
                errors.append(f"{label}: falsify entry must be an object")
                continue
            for key in ("test", "case", "expectation"):
                if not str(item.get(key) or "").strip():
                    errors.append(f"{label}: falsify missing {key}")
            test_path = ROOT / str(item.get("test") or "")
            case = str(item.get("case") or "")
            if not test_path.exists():
                errors.append(f"{label}: falsify test not found: {item.get('test')}")
            elif case and case not in test_path.read_text(encoding="utf-8"):
                errors.append(f"{label}: falsify case not found: {case}")
        code = cap.get("code") if isinstance(cap.get("code"), dict) else {}
        entrypoints = code.get("entrypoints") or []
        if not entrypoints:
            errors.append(f"{label}: no code entrypoints")
        for entry in entrypoints:
            if not isinstance(entry, dict):
                errors.append(f"{label}: entrypoint must be an object")
                continue
            if entry.get("file"):
                if not (ROOT / str(entry["file"])).exists():
                    errors.append(f"{label}: file not found: {entry['file']}")
            elif entry.get("route"):
                parts = str(entry["route"]).split(" ", 1)
                if len(parts) != 2 or (parts[0].upper(), parts[1]) not in routes:
                    errors.append(f"{label}: route not found: {entry['route']}")
            else:
                errors.append(f"{label}: entrypoint needs file or route")
        if contract:
            digest = fingerprint(contract)
            if digest in prints:
                warnings.append(f"{label}: contract fingerprint equals {prints[digest]}")
            prints[digest] = label
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        manifest = load_manifest(args.manifest)
        errors, warnings = validate(manifest, route_set())
    except Exception as exc:  # noqa: BLE001
        print(f"CAPABILITY_MANIFEST_ERROR: {exc}", file=sys.stderr)
        return 2
    result = {
        "ok": not errors,
        "capabilities": len(manifest.get("capabilities", [])),
        "errors": errors,
        "warnings": warnings,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"capabilities={result['capabilities']} errors={len(errors)} warnings={len(warnings)}")
        for item in errors:
            print(f"ERROR {item}")
        for item in warnings:
            print(f"WARN  {item}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
