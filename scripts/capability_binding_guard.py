#!/usr/bin/env python3
"""Validate capability-manifest to runtime-plugin bindings.

A capability may declare ``runtime_plugin``; if it does, the id must exist in
``plugins/manifests/*.yaml``. Runtime manifests may declare ``capability_id``;
the reverse must also resolve. Existing entries without either field are
allowed, so this gate can be enabled before bio capabilities are added.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CAPABILITIES = ROOT / "docs" / "capabilities" / "manifest.yaml"
PLUGIN_DIR = ROOT / "plugins" / "manifests"


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def validate() -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    caps = load_yaml(CAPABILITIES).get("capabilities") or []
    cap_ids = {str(cap.get("id")) for cap in caps if cap.get("id")}
    plugins: dict[str, dict] = {}
    for path in sorted(PLUGIN_DIR.glob("*.yaml")):
        data = load_yaml(path)
        pid = str(data.get("id") or "").strip()
        if not pid:
            errors.append(f"{path.name}: missing id")
            continue
        if pid in plugins:
            errors.append(f"{path.name}: duplicate plugin id {pid}")
        plugins[pid] = data

    for cap in caps:
        cid = str(cap.get("id") or "")
        plugin_id = str(cap.get("runtime_plugin") or "").strip()
        if plugin_id and plugin_id not in plugins:
            errors.append(f"{cid}: runtime_plugin not found: {plugin_id}")
    for pid, data in plugins.items():
        cid = str(data.get("capability_id") or "").strip()
        if cid and cid not in cap_ids:
            errors.append(f"{pid}: capability_id not found: {cid}")
    if not plugins:
        warnings.append("no runtime manifests found")
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    errors, warnings = validate()
    result = {"ok": not errors, "errors": errors, "warnings": warnings}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("===== capability binding guard =====")
        for item in errors:
            print(f"ERROR {item}")
        for item in warnings:
            print(f"WARN  {item}")
        print("CAPABILITY_BINDING_OK" if not errors else "CAPABILITY_BINDING_FAILED")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
