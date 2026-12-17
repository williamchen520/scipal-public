#!/usr/bin/env python3
"""Validate plugin manifests and the no-core-internals boundary."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from plugins.sdk import PluginError, load_manifest

PLUGIN_DIR = ROOT / "plugins"
FORBIDDEN = ("services", "routes", "build_db", "code_rag", "mcp_server")
LLM_MODULE = "services.review.llm_client"
LLM_MODULE_ALLOWED_IMPORTS = {"create_llm_client", "LLMError"}
LLM_HTTP_ENDPOINTS = ("/api/chat", "/chat/completions")


def _module_for(manifest) -> str:
    return manifest.entrypoint.partition(":")[0]


def check_manifest_declarations(manifest) -> list[str]:
    errors = []
    if manifest.kind not in {"rag", "agent", "tool", "service"}:
        errors.append(f"{manifest.plugin_id}: invalid/missing kind")
    if not manifest.data_scopes:
        errors.append(f"{manifest.plugin_id}: missing data_scopes")
    if not manifest.health:
        errors.append(f"{manifest.plugin_id}: missing health")
    if not manifest.audit.get("required"):
        errors.append(f"{manifest.plugin_id}: audit.required must be true")
    if not manifest.capabilities:
        errors.append(f"{manifest.plugin_id}: missing capabilities")
    return errors


def check_plugin(directory: Path) -> list[str]:
    errors = []
    manifest_path = directory / "plugin.toml"
    if not manifest_path.exists():
        return [f"{directory.name}: missing plugin.toml"]
    try:
        manifest = load_manifest(manifest_path)
    except PluginError as exc:
        return [f"{directory.name}: {exc}"]
    errors.extend(check_manifest_declarations(manifest))
    module = _module_for(manifest)
    module_path = directory / (module.rsplit(".", 1)[-1] + ".py")
    if not module_path.exists():
        errors.append(f"{directory.name}: entrypoint module not found: {module_path.name}")
    for path in sorted(directory.rglob("*.py")):
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path.name
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            errors.append(f"{rel}: syntax error: {exc.msg}")
            continue
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                if name.split(".", 1)[0] in FORBIDDEN:
                    errors.append(
                        f"{rel}:{node.lineno}: plugin imports core internal {name}"
                    )
    return errors


def check_plugin_model_gateway(path: Path) -> list[str]:
    """Reject plugin code that bypasses ModelGateway."""
    errors: list[str] = []
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as exc:
        return [f"{path}: syntax error: {exc.msg}"]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == LLM_MODULE:
                    errors.append(f"{path}:{node.lineno}: plugin imports LLMClient module directly")
        elif isinstance(node, ast.ImportFrom) and node.module == LLM_MODULE:
            for alias in node.names:
                if alias.name not in LLM_MODULE_ALLOWED_IMPORTS:
                    errors.append(
                        f"{path}:{node.lineno}: plugin imports {alias.name}; use create_llm_client/ModelGateway"
                    )
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name == "LLMClient":
                errors.append(f"{path}:{node.lineno}: plugin instantiates LLMClient directly")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for endpoint in LLM_HTTP_ENDPOINTS:
                if endpoint in node.value:
                    errors.append(
                        f"{path}:{node.lineno}: plugin calls model endpoint {endpoint} directly"
                    )
    return errors


def main() -> int:
    errors = []
    manifests = sorted(PLUGIN_DIR.glob("*/plugin.toml"))
    if not manifests:
        errors.append("no plugins found")
    for manifest in manifests:
        errors.extend(check_plugin(manifest.parent))
    for path in sorted(PLUGIN_DIR.rglob("*.py")):
        errors.extend(check_plugin_model_gateway(path))
    if errors:
        for error in errors:
            print(f"ERROR {error}")
        return 1
    print(f"plugins={len(manifests)} errors=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
