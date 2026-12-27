#!/usr/bin/env python3
"""Scaffold a disabled-by-default SciPal plugin."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

PLUGIN_ID = re.compile(r"^[a-z][a-z0-9_]{1,63}$")


def _class_name(plugin_id: str) -> str:
    return "".join(part.capitalize() for part in plugin_id.split("_") if part) + "Plugin"


def scaffold(plugin_id: str, dest: Path, *, force: bool = False) -> Path:
    if not PLUGIN_ID.match(plugin_id):
        raise ValueError("plugin id must match ^[a-z][a-z0-9_]{1,63}$")
    target = dest / plugin_id
    if target.exists() and any(target.iterdir()) and not force:
        raise ValueError(f"target already exists and is not empty: {target}")
    target.mkdir(parents=True, exist_ok=True)
    (target / "__init__.py").write_text("", encoding="utf-8")
    (target / "plugin.toml").write_text(
        f'id = "{plugin_id}"\n'
        'version = "0.1.0"\n'
        'core_api = "1"\n'
        f'entrypoint = "plugins.{plugin_id}.plugin:register"\n'
        "enabled = false\n"
        'description = "TODO"\n',
        encoding="utf-8",
    )
    (target / "plugin.py").write_text(
        "from __future__ import annotations\n\n"
        "from flask import Blueprint\n\n\n"
        "def register(ctx):\n"
        f'    bp = Blueprint("{plugin_id}", __name__, url_prefix="/api/{plugin_id}")\n\n'
        f'    @bp.get("/health")\n'
        "    def health():\n"
        f'        return {{"ok": True, "plugin": "{plugin_id}"}}\n\n'
        "    return bp\n",
        encoding="utf-8",
    )
    return target


def scaffold_sdk(plugin_id: str, dest: Path, *, force: bool = False) -> tuple[Path, Path, Path]:
    """Scaffold the manifest/port/adapter SDK layout, disabled as candidate."""
    if not PLUGIN_ID.match(plugin_id):
        raise ValueError("plugin id must match ^[a-z][a-z0-9_]{1,63}$")
    manifests = dest / "manifests"
    ports = dest / "ports"
    adapters = dest / "adapters"
    targets = [
        manifests / f"{plugin_id}.yaml",
        ports / f"{plugin_id}.json",
        adapters / f"{plugin_id}.py",
    ]
    for target in targets:
        if target.exists() and not force:
            raise ValueError(f"target already exists: {target}")
    for directory in (manifests, ports, adapters):
        directory.mkdir(parents=True, exist_ok=True)
    class_name = _class_name(plugin_id)
    targets[0].write_text(
        f"id: {plugin_id}\n"
        f"port: {plugin_id}\n"
        "version: 0.1.0\n"
        f"entrypoint: plugins.adapters.{plugin_id}:{class_name}\n"
        "license: AGPL-3.0-only\n"
        "description: TODO\n"
        "kind: tool\n"
        "data_scopes: [public]\n"
        "status: candidate\n"
        "effect_class: read_only\n"
        "idempotency_support: none\n"
        "cancel_semantics: unsupported\n"
        "capabilities:\n"
        "  streaming: false\n"
        "  network: false\n"
        "permissions:\n"
        "  network: false\n"
        "  read_files: false\n"
        "  write_files: false\n"
        "  secrets: false\n"
        "health:\n"
        "  mode: local\n"
        "audit:\n"
        "  required: true\n"
        "  model_metadata: false\n",
        encoding="utf-8",
    )
    targets[1].write_text(
        '{\n'
        f'  "id": "{plugin_id}",\n'
        '  "version": "0.1.0",\n'
        '  "description": "SDK port template.",\n'
        '  "input_schema": {\n'
        '    "type": "object", "required": ["text"],\n'
        '    "properties": {"text": {"type": "string"}},\n'
        '    "additionalProperties": false\n'
        '  },\n'
        '  "output_schema": {\n'
        '    "type": "object", "required": ["echo", "length"],\n'
        '    "properties": {\n'
        '      "echo": {"type": "string"},\n'
        '      "length": {"type": "integer", "minimum": 0}\n'
        '    },\n'
        '    "additionalProperties": false\n'
        '  }\n'
        '}\n',
        encoding="utf-8",
    )
    targets[2].write_text(
        "from __future__ import annotations\n\n\n"
        f"class {class_name}:\n"
        f'    name = "{plugin_id}"\n'
        '    version = "0.1.0"\n\n'
        "    def run(self, payload: dict) -> dict:\n"
        '        text = str(payload.get("text") or "")\n'
        '        return {"echo": text, "length": len(text)}\n',
        encoding="utf-8",
    )
    return tuple(targets)  # type: ignore[return-value]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", required=True)
    parser.add_argument("--dest", default="plugins")
    parser.add_argument("--force", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sdk", action="store_true", help="create SDK layout (default)")
    mode.add_argument("--legacy", action="store_true", help="create legacy Flask plugin.toml layout")
    args = parser.parse_args(argv)
    if not args.legacy:
        targets = scaffold_sdk(args.id, Path(args.dest), force=args.force)
        print("created " + ", ".join(str(item) for item in targets))
    else:
        target = scaffold(args.id, Path(args.dest), force=args.force)
        print(f"created {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
