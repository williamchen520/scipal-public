"""Minimal plugin contract: manifest, context, load/register."""

from __future__ import annotations

import importlib
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

PLUGIN_ID = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
CORE_API = "1"
EFFECT_CLASSES = {"read_only", "idempotent_write", "external_side_effect", "irreversible", "unknown"}
IDEMPOTENCY_SUPPORT = {"none", "keyed", "provider", "unknown"}
CANCEL_SEMANTICS = {"unsupported", "best_effort", "supported", "unknown"}
PLUGIN_KINDS = {"rag", "agent", "tool", "service"}
MODEL_BINDING_KEYS = {"provider", "model", "api_key_ref"}
API_KEY_REF_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


class PluginError(RuntimeError):
    pass


@dataclass(frozen=True)
class PluginManifest:
    plugin_id: str
    version: str
    core_api: str
    entrypoint: str
    description: str = ""
    kind: str = "service"
    capabilities: dict[str, Any] = field(default_factory=dict)
    data_scopes: list[str] = field(default_factory=list)
    health: dict[str, Any] = field(default_factory=dict)
    audit: dict[str, Any] = field(default_factory=dict)
    enabled: bool = False
    effect_class: str = "unknown"
    idempotency_support: str = "unknown"
    idempotency_key_required: bool = False
    receipt_schema: dict[str, Any] = field(default_factory=dict)
    cancel_semantics: str = "unknown"
    compensation_supported: bool = False
    external_operation_id_field: str = ""
    model_binding: dict[str, Any] = field(default_factory=dict)
    directory: Path | None = None


@dataclass
class PluginContext:
    app: Any
    root: Path
    manifest: PluginManifest


def load_manifest(path: Path) -> PluginManifest:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    plugin_id = str(data.get("id") or "").strip()
    version = str(data.get("version") or "").strip()
    core_api = str(data.get("core_api") or "").strip()
    entrypoint = str(data.get("entrypoint") or "").strip()
    if not PLUGIN_ID.match(plugin_id):
        raise PluginError(f"invalid plugin id: {plugin_id!r}")
    if not version:
        raise PluginError(f"{plugin_id}: version is required")
    if core_api != CORE_API:
        raise PluginError(f"{plugin_id}: core_api must be {CORE_API}")
    if ":" not in entrypoint:
        raise PluginError(f"{plugin_id}: entrypoint must be module:callable")
    effect_class = str(data.get("effect_class") or "unknown")
    idempotency_support = str(data.get("idempotency_support") or "unknown")
    cancel_semantics = str(data.get("cancel_semantics") or "unknown")
    receipt_schema = data.get("receipt_schema") or {}
    if effect_class not in EFFECT_CLASSES:
        raise PluginError(f"{plugin_id}: invalid effect_class: {effect_class!r}")
    if idempotency_support not in IDEMPOTENCY_SUPPORT:
        raise PluginError(f"{plugin_id}: invalid idempotency_support: {idempotency_support!r}")
    if cancel_semantics not in CANCEL_SEMANTICS:
        raise PluginError(f"{plugin_id}: invalid cancel_semantics: {cancel_semantics!r}")
    if not isinstance(receipt_schema, dict):
        raise PluginError(f"{plugin_id}: receipt_schema must be an object")
    kind = str(data.get("kind") or "service")
    if kind not in PLUGIN_KINDS:
        raise PluginError(f"{plugin_id}: invalid kind: {kind!r}")
    capabilities = data.get("capabilities") or {}
    data_scopes = data.get("data_scopes") or []
    health = data.get("health") or {}
    audit = data.get("audit") or {}
    if not isinstance(capabilities, dict) or not isinstance(health, dict) or not isinstance(audit, dict):
        raise PluginError(f"{plugin_id}: capabilities/health/audit must be objects")
    if not isinstance(data_scopes, list) or any(not isinstance(item, str) or not item for item in data_scopes):
        raise PluginError(f"{plugin_id}: data_scopes must be a list of strings")
    model_binding = data.get("model_binding") or {}
    if not isinstance(model_binding, dict):
        raise PluginError(f"{plugin_id}: model_binding must be an object")
    unknown_binding = set(model_binding) - MODEL_BINDING_KEYS
    if unknown_binding:
        raise PluginError(f"{plugin_id}: unknown model_binding keys: {sorted(unknown_binding)}")
    for key, value in model_binding.items():
        if not isinstance(value, str):
            raise PluginError(f"{plugin_id}: model_binding.{key} must be a string")
    api_key_ref = str(model_binding.get("api_key_ref") or "")
    if api_key_ref and not API_KEY_REF_RE.match(api_key_ref):
        raise PluginError(f"{plugin_id}: model_binding.api_key_ref must be an env var name")
    return PluginManifest(
        plugin_id=plugin_id,
        version=version,
        core_api=core_api,
        entrypoint=entrypoint,
        description=str(data.get("description") or ""),
        kind=kind,
        capabilities=dict(capabilities),
        data_scopes=list(data_scopes),
        health=dict(health),
        audit=dict(audit),
        enabled=bool(data.get("enabled", False)),
        effect_class=effect_class,
        idempotency_support=idempotency_support,
        idempotency_key_required=bool(data.get("idempotency_key_required", False)),
        receipt_schema=receipt_schema,
        cancel_semantics=cancel_semantics,
        compensation_supported=bool(data.get("compensation_supported", False)),
        external_operation_id_field=str(data.get("external_operation_id_field") or ""),
        model_binding=dict(model_binding),
        directory=path.parent,
    )


def load_plugin(manifest: PluginManifest, app: Any, root: Path | None = None) -> Any:
    module_name, _, attr = manifest.entrypoint.partition(":")
    try:
        module = importlib.import_module(module_name)
        register: Callable[[PluginContext], Any] = getattr(module, attr)
    except (ImportError, AttributeError) as exc:
        raise PluginError(f"{manifest.plugin_id}: cannot load {manifest.entrypoint}") from exc
    context = PluginContext(app=app, root=root or Path.cwd(), manifest=manifest)
    result = register(context)
    if result is not None:
        app.register_blueprint(result)
    return result
