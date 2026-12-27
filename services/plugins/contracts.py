"""Plugin port contracts and run records.

This is the M0 infrastructure layer: a plugin declares a manifest, the core
loads it, validates input/output against a port schema, and records one
``PluginRun`` per invocation. No plugin may write SciPal tables directly.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional

PLUGIN_ID_RE = re.compile(r"^[a-z][a-z0-9._-]{1,80}$")
ENTRYPOINT_RE = re.compile(r"^[A-Za-z_][\w.]*:[A-Za-z_][\w.]*$")
RUN_ID_PREFIX = "run_"
MODEL_BINDING_KEYS = {"provider", "model", "api_key_ref"}
API_KEY_REF_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
EFFECT_CLASSES = {"read_only", "idempotent_write", "external_side_effect", "irreversible", "unknown"}
IDEMPOTENCY_SUPPORT = {"none", "keyed", "provider", "unknown"}
CANCEL_SEMANTICS = {"unsupported", "best_effort", "supported", "unknown"}
EFFECT_FIELDS = {
    "effect_class", "idempotency_support", "idempotency_key_required",
    "receipt_schema", "cancel_semantics", "compensation_supported",
    "external_operation_id_field",
}
PLUGIN_KINDS = {"rag", "agent", "tool", "service"}
PLUGIN_LIFECYCLE_STATES = {"candidate", "active", "deprecated", "retired"}
PLUGIN_PERMISSIONS = {"network", "read_files", "write_files", "secrets"}
PLUGIN_RUNNABLE_STATES = {"active", "deprecated"}


def _version_parts(value: str) -> tuple[int, ...]:
    text = str(value or "").strip()
    if text.startswith("v"):
        text = text[1:]
    text = text.split("+", 1)[0].split("-", 1)[0]
    parts = text.split(".")
    if not parts or any(not part.isdigit() for part in parts):
        raise ValueError(f"invalid version: {value!r}")
    return tuple(int(part) for part in parts)


def version_matches(version: str, constraint: str) -> bool:
    """Small semver-style matcher for plugin dependency constraints."""
    text = str(constraint or "*").strip()
    if text in {"", "*", "any"}:
        return True
    try:
        left = _version_parts(version)
    except ValueError:
        return False
    for item in text.split(","):
        item = item.strip()
        if not item:
            continue
        op = "=="
        for prefix in (">=", "<=", "==", ">", "<", "="):
            if item.startswith(prefix):
                op = prefix
                item = item[len(prefix):].strip()
                break
        try:
            right = _version_parts(item)
        except ValueError:
            return False
        size = max(len(left), len(right))
        a = left + (0,) * (size - len(left))
        b = right + (0,) * (size - len(right))
        if op == ">=" and not a >= b:
            return False
        if op == ">" and not a > b:
            return False
        if op == "<=" and not a <= b:
            return False
        if op == "<" and not a < b:
            return False
        if op in {"=", "=="} and not a == b:
            return False
    return True


def valid_version_constraint(constraint: str) -> bool:
    text = str(constraint or "*").strip()
    if text in {"", "*", "any"}:
        return True
    for item in text.split(","):
        item = item.strip()
        if not item:
            continue
        for prefix in (">=", "<=", "==", ">", "<", "="):
            if item.startswith(prefix):
                item = item[len(prefix):].strip()
                break
        try:
            _version_parts(item)
        except ValueError:
            return False
    return True


class PluginError(ValueError):
    """Base error for plugin infrastructure."""


class ManifestError(PluginError):
    """Invalid plugin manifest or port schema."""


class PluginNotFound(PluginError):
    """Unknown plugin id."""


class PluginExecutionError(PluginError):
    """Plugin failed, timed out, or returned an invalid payload."""


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_run_id() -> str:
    return f"{RUN_ID_PREFIX}{uuid.uuid4().hex[:16]}"


@dataclass(frozen=True)
class PortSpec:
    """A core-owned port schema.

    The port id is referenced by ``PluginManifest.port``. Input/output are
    JSON Schema objects, validated by :class:`services.plugins.runner.PluginRunner`.
    """

    id: str
    version: str
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    description: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any], *, source: str = "") -> "PortSpec":
        if not isinstance(data, dict):
            raise ManifestError(f"port must be an object: {source}")
        for key in ("id", "version", "input_schema", "output_schema"):
            if not data.get(key):
                raise ManifestError(f"port missing {key}: {source}")
        if not PLUGIN_ID_RE.match(str(data["id"])):
            raise ManifestError(f"invalid port id: {data['id']!r}")
        if not isinstance(data["input_schema"], dict) or not isinstance(
            data["output_schema"], dict
        ):
            raise ManifestError(f"port schemas must be objects: {source}")
        return cls(
            id=str(data["id"]),
            version=str(data["version"]),
            input_schema=data["input_schema"],
            output_schema=data["output_schema"],
            description=str(data.get("description") or ""),
        )

    def summary(self) -> Dict[str, Any]:
        return {"id": self.id, "version": self.version, "description": self.description}


@dataclass(frozen=True)
class PluginManifest:
    id: str
    port: str
    version: str
    entrypoint: str
    license: str
    description: str = ""
    kind: str = "service"
    capabilities: Dict[str, Any] = field(default_factory=dict)
    data_scopes: list[str] = field(default_factory=list)
    health: Dict[str, Any] = field(default_factory=dict)
    audit: Dict[str, Any] = field(default_factory=dict)
    runtime: Dict[str, Any] = field(default_factory=dict)
    effect_class: str = "unknown"
    idempotency_support: str = "unknown"
    idempotency_key_required: bool = False
    receipt_schema: Dict[str, Any] = field(default_factory=dict)
    cancel_semantics: str = "unknown"
    compensation_supported: bool = False
    external_operation_id_field: str = ""
    model_binding: Dict[str, Any] = field(default_factory=dict)
    status: str = "active"
    depends_on: list[dict[str, str]] = field(default_factory=list)
    permissions: Dict[str, bool] = field(default_factory=dict)
    path: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any], *, source: str = "") -> "PluginManifest":
        if not isinstance(data, dict):
            raise ManifestError(f"manifest must be an object: {source}")
        for key in ("id", "port", "version", "entrypoint", "license"):
            if not data.get(key):
                raise ManifestError(f"manifest missing {key}: {source}")
        if not PLUGIN_ID_RE.match(str(data["id"])):
            raise ManifestError(f"invalid plugin id: {data['id']!r}")
        if not PLUGIN_ID_RE.match(str(data["port"])):
            raise ManifestError(f"invalid port id: {data['port']!r}")
        if not ENTRYPOINT_RE.match(str(data["entrypoint"])):
            raise ManifestError(
                f"invalid entrypoint (expected module:Class): {data['entrypoint']!r}"
            )
        capabilities = data.get("capabilities") or {}
        kind = str(data.get("kind") or "service")
        if kind not in PLUGIN_KINDS:
            raise ManifestError(f"invalid kind: {kind!r}")
        data_scopes = data.get("data_scopes") or []
        if (
            not isinstance(data_scopes, list)
            or any(not isinstance(item, str) or not item for item in data_scopes)
        ):
            raise ManifestError("data_scopes must be a list of strings")
        health = data.get("health") or {}
        audit = data.get("audit") or {}
        if not isinstance(health, dict) or not isinstance(audit, dict):
            raise ManifestError("health/audit must be objects")
        runtime = data.get("runtime") or {}
        if not isinstance(capabilities, dict) or not isinstance(runtime, dict):
            raise ManifestError(f"capabilities/runtime must be objects: {source}")
        effect_class = str(data.get("effect_class") or "unknown")
        idempotency_support = str(data.get("idempotency_support") or "unknown")
        cancel_semantics = str(data.get("cancel_semantics") or "unknown")
        receipt_schema = data.get("receipt_schema") or {}
        if effect_class not in EFFECT_CLASSES:
            raise ManifestError(f"invalid effect_class: {effect_class!r}")
        if idempotency_support not in IDEMPOTENCY_SUPPORT:
            raise ManifestError(f"invalid idempotency_support: {idempotency_support!r}")
        if cancel_semantics not in CANCEL_SEMANTICS:
            raise ManifestError(f"invalid cancel_semantics: {cancel_semantics!r}")
        if not isinstance(receipt_schema, dict):
            raise ManifestError("receipt_schema must be an object")
        model_binding = data.get("model_binding") or {}
        if not isinstance(model_binding, dict):
            raise ManifestError("model_binding must be an object")
        unknown_binding = set(model_binding) - MODEL_BINDING_KEYS
        if unknown_binding:
            raise ManifestError(f"unknown model_binding keys: {sorted(unknown_binding)}")
        for key, value in model_binding.items():
            if not isinstance(value, str):
                raise ManifestError(f"model_binding.{key} must be a string")
        api_key_ref = str(model_binding.get("api_key_ref") or "")
        if api_key_ref and not API_KEY_REF_RE.match(api_key_ref):
            raise ManifestError("model_binding.api_key_ref must be an env var name")
        status = str(data.get("status") or "active").strip().lower()
        if status not in PLUGIN_LIFECYCLE_STATES:
            raise ManifestError(f"invalid plugin lifecycle status: {status!r}")
        raw_depends = data.get("depends_on") or []
        if not isinstance(raw_depends, list):
            raise ManifestError("depends_on must be a list")
        depends_on: list[dict[str, str]] = []
        for item in raw_depends:
            if not isinstance(item, dict):
                raise ManifestError("depends_on entries must be objects")
            plugin_id = str(item.get("plugin_id") or item.get("id") or "").strip()
            constraint = str(item.get("version") or "*").strip()
            if not plugin_id or not PLUGIN_ID_RE.match(plugin_id):
                raise ManifestError(f"invalid dependency plugin_id: {plugin_id!r}")
            if not valid_version_constraint(constraint):
                raise ManifestError(f"invalid dependency version constraint: {constraint!r}")
            depends_on.append({"plugin_id": plugin_id, "version": constraint})
        raw_permissions = data.get("permissions") or {}
        if not isinstance(raw_permissions, dict):
            raise ManifestError("permissions must be an object")
        unknown_permissions = set(raw_permissions) - PLUGIN_PERMISSIONS
        if unknown_permissions:
            raise ManifestError(f"unknown permissions: {sorted(unknown_permissions)}")
        if any(not isinstance(value, bool) for value in raw_permissions.values()):
            raise ManifestError("permission values must be booleans")
        permissions = {key: False for key in sorted(PLUGIN_PERMISSIONS)}
        permissions.update({key: bool(value) for key, value in raw_permissions.items()})
        return cls(
            id=str(data["id"]),
            port=str(data["port"]),
            version=str(data["version"]),
            entrypoint=str(data["entrypoint"]),
            license=str(data["license"]),
            description=str(data.get("description") or ""),
            kind=kind,
            capabilities=capabilities,
            data_scopes=list(data_scopes),
            health=dict(health),
            audit=dict(audit),
            runtime=runtime,
            effect_class=effect_class,
            idempotency_support=idempotency_support,
            idempotency_key_required=bool(data.get("idempotency_key_required", False)),
            receipt_schema=receipt_schema,
            cancel_semantics=cancel_semantics,
            compensation_supported=bool(data.get("compensation_supported", False)),
            external_operation_id_field=str(data.get("external_operation_id_field") or ""),
            model_binding=dict(model_binding),
            status=status,
            depends_on=depends_on,
            permissions=permissions,
            path=str(source) if source else None,
        )

    @property
    def module(self) -> str:
        return self.entrypoint.split(":", 1)[0]

    @property
    def class_name(self) -> str:
        return self.entrypoint.split(":", 1)[1]

    def summary(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "port": self.port,
            "version": self.version,
            "license": self.license,
            "description": self.description,
            "kind": self.kind,
            "capabilities": self.capabilities,
            "data_scopes": self.data_scopes,
            "health": self.health,
            "audit": self.audit,
            "effect_class": self.effect_class,
            "idempotency_support": self.idempotency_support,
            "idempotency_key_required": self.idempotency_key_required,
            "receipt_schema": self.receipt_schema,
            "cancel_semantics": self.cancel_semantics,
            "compensation_supported": self.compensation_supported,
            "external_operation_id_field": self.external_operation_id_field,
            "model_binding": self.model_binding,
            "status": self.status,
            "depends_on": self.depends_on,
            "permissions": self.permissions,
        }


@dataclass
class PluginRun:
    """One plugin invocation, suitable for JSONL provenance."""

    run_id: str
    plugin_id: str
    plugin_version: str
    port: str
    dataset_hash: str
    seed: Optional[int]
    config: Dict[str, Any]
    input: Dict[str, Any]
    output: Optional[Dict[str, Any]]
    latency_ms: float
    error: Optional[str] = None
    started_at: str = field(default_factory=now_utc)
    task_id: str = ""
    correlation_id: str = ""
    decision_trace: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "plugin_id": self.plugin_id,
            "plugin_version": self.plugin_version,
            "port": self.port,
            "dataset_hash": self.dataset_hash,
            "seed": self.seed,
            "config": self.config,
            "task_id": self.task_id,
            "correlation_id": self.correlation_id,
            "decision_trace": self.decision_trace,
            "input": self.input,
            "output": self.output,
            "latency_ms": self.latency_ms,
            "error": self.error,
            "started_at": self.started_at,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)


# The plan calls this a "PortContract"; the concrete schema object is PortSpec.
PortContract = PortSpec
