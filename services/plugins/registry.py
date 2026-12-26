"""Plugin discovery and manifest validation.

The registry only reads manifests/port schemas and imports declared adapters.
It does not execute arbitrary code paths outside the declared entrypoint.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from .contracts import (
    ManifestError,
    PluginManifest,
    PluginNotFound,
    PortSpec,
    version_matches,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_PLUGINS_DIR = PROJECT_ROOT / "plugins"


def plugins_dir() -> Path:
    return Path(os.environ.get("SCIPAL_PLUGINS_DIR") or DEFAULT_PLUGINS_DIR)


class PluginRegistry:
    """Load ``plugins/manifests/*.yaml`` and ``plugins/ports/*.json``."""

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root) if root is not None else plugins_dir()
        self._plugins: Dict[str, PluginManifest] = {}
        self._ports: Dict[str, PortSpec] = {}
        self._adapters: Dict[str, Any] = {}
        self._loaded = False

    # ------------------------------------------------------------------ load
    def load(self) -> "PluginRegistry":
        manifests_dir = self.root / "manifests"
        ports_dir = self.root / "ports"
        if not manifests_dir.is_dir():
            raise ManifestError(f"missing manifests dir: {manifests_dir}")
        if not ports_dir.is_dir():
            raise ManifestError(f"missing ports dir: {ports_dir}")

        ports: Dict[str, PortSpec] = {}
        for path in sorted(ports_dir.glob("*.json")):
            data = self._read_json(path)
            spec = PortSpec.from_dict(data, source=str(path))
            if spec.id in ports:
                raise ManifestError(f"duplicate port id: {spec.id}")
            ports[spec.id] = spec

        plugins: Dict[str, PluginManifest] = {}
        for path in sorted(manifests_dir.glob("*.yaml")):
            data = self._read_yaml(path)
            manifest = PluginManifest.from_dict(data, source=str(path))
            if manifest.id in plugins:
                raise ManifestError(f"duplicate plugin id: {manifest.id}")
            if manifest.port not in ports:
                raise ManifestError(
                    f"plugin {manifest.id!r} references unknown port {manifest.port!r}"
                )
            plugins[manifest.id] = manifest

        self._validate_dependencies(plugins)

        self._plugins = plugins
        self._ports = ports
        self._loaded = True
        return self

    @staticmethod
    def _validate_dependencies(plugins: Dict[str, PluginManifest]) -> None:
        for manifest in plugins.values():
            for dependency in manifest.depends_on:
                target_id = dependency["plugin_id"]
                target = plugins.get(target_id)
                if target is None:
                    raise ManifestError(
                        f"plugin {manifest.id!r} depends on missing plugin {target_id!r}"
                    )
                if target.status == "retired":
                    raise ManifestError(
                        f"plugin {manifest.id!r} depends on retired plugin {target_id!r}"
                    )
                if not version_matches(target.version, dependency["version"]):
                    raise ManifestError(
                        f"plugin {manifest.id!r} requires {target_id} "
                        f"{dependency['version']!r}, found {target.version!r}"
                    )
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(plugin_id: str) -> None:
            if plugin_id in visiting:
                raise ManifestError(f"plugin dependency cycle at {plugin_id!r}")
            if plugin_id in visited:
                return
            visiting.add(plugin_id)
            for dependency in plugins[plugin_id].depends_on:
                visit(dependency["plugin_id"])
            visiting.remove(plugin_id)
            visited.add(plugin_id)

        for plugin_id in plugins:
            visit(plugin_id)

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    @staticmethod
    def _read_json(path: Path) -> Dict[str, Any]:
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise ManifestError(f"cannot read {path.name}: {exc}") from exc
        if not isinstance(data, dict):
            raise ManifestError(f"expected JSON object: {path.name}")
        return data

    @staticmethod
    def _read_yaml(path: Path) -> Dict[str, Any]:
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise ManifestError(f"cannot read {path.name}: {exc}") from exc
        if not isinstance(data, dict):
            raise ManifestError(f"expected YAML object: {path.name}")
        return data

    # --------------------------------------------------------------- access
    def list_plugins(self, *, include_retired: bool = True) -> List[Dict[str, Any]]:
        self._ensure_loaded()
        plugins = [
            self._plugins[key]
            for key in sorted(self._plugins)
            if include_retired or self._plugins[key].status != "retired"
        ]
        return [manifest.summary() for manifest in plugins]

    def get(self, plugin_id: str) -> PluginManifest:
        self._ensure_loaded()
        manifest = self._plugins.get(plugin_id)
        if manifest is None:
            raise PluginNotFound(f"unknown plugin: {plugin_id}")
        return manifest

    def get_port(self, port_id: str) -> PortSpec:
        self._ensure_loaded()
        spec = self._ports.get(port_id)
        if spec is None:
            raise PluginNotFound(f"unknown port: {port_id}")
        return spec

    def load_adapter(self, plugin_id: str) -> Any:
        """Import and instantiate the declared adapter class (cached per registry)."""
        if plugin_id in self._adapters:
            return self._adapters[plugin_id]
        manifest = self.get(plugin_id)
        if manifest.status not in {"active", "deprecated"}:
            raise ManifestError(
                f"plugin {plugin_id!r} is not runnable in status {manifest.status!r}"
            )
        try:
            module = importlib.import_module(manifest.module)
        except ImportError as exc:
            raise ManifestError(
                f"cannot import {manifest.module!r} for plugin {plugin_id!r}: {exc}"
            ) from exc
        try:
            cls = getattr(module, manifest.class_name)
        except AttributeError as exc:
            raise ManifestError(
                f"entrypoint class missing: {manifest.entrypoint}"
            ) from exc
        try:
            adapter = cls()
        except Exception as exc:  # noqa: BLE001 - surface a manifest-level error
            raise ManifestError(f"cannot instantiate {manifest.entrypoint}: {exc}") from exc
        if not callable(getattr(adapter, "run", None)):
            raise ManifestError(f"adapter has no run(): {manifest.entrypoint}")
        if callable(getattr(adapter, "bind_manifest", None)):
            adapter.bind_manifest(manifest)
        self._adapters[plugin_id] = adapter
        return adapter

    def summary(self) -> Dict[str, Any]:
        self._ensure_loaded()
        return {
            "root": str(self.root),
            "plugins": self.list_plugins(),
            "ports": [spec.summary() for spec in sorted(self._ports.values(), key=lambda x: x.id)],
        }

    def compatibility_matrix(self) -> List[Dict[str, Any]]:
        """Return declarative dependency compatibility rows for the marketplace."""
        self._ensure_loaded()
        rows: List[Dict[str, Any]] = []
        for plugin_id in sorted(self._plugins):
            manifest = self._plugins[plugin_id]
            for dependency in manifest.depends_on:
                target = self._plugins.get(dependency["plugin_id"])
                rows.append({
                    "plugin_id": manifest.id,
                    "plugin_version": manifest.version,
                    "plugin_status": manifest.status,
                    "depends_on": dependency["plugin_id"],
                    "constraint": dependency["version"],
                    "resolved_version": target.version if target else "",
                    "satisfied": bool(
                        target
                        and target.status != "retired"
                        and version_matches(target.version, dependency["version"])
                    ),
                })
        return rows
