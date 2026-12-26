#!/usr/bin/env python3
"""L1 test layer manifest: every unittest module gets one explicit layer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tests" / "test_layers.json"
SUITES = ROOT / "tests" / "test_suites.json"

DEFAULT_LAYER = "unit"
LAYERS = {
    "unit": {
        "description": "Default unit regression tests.",
        "run_in_pr": True,
    },
    "integration": {
        "description": "Route, API, PostgreSQL, runtime or environment integration modules.",
        "run_in_pr": True,
    },
    "smoke_fast": {
        "description": "Small fast smoke tests for every PR.",
        "run_in_pr": True,
    },
    "coldstart_smoke": {
        "description": "Repository-wide audit and clean-start heavy tests.",
        "run_in_pr": False,
    },
}
COLDSTART_MODULES = frozenset({
    "test_clean_machine_smoke",
    "test_guard_provenance",
    "test_no_bare_except",
    "test_code_graph_bindings",
    "test_select_limit_audit",
    "test_cross_schema_write_guard",
})
SMOKE_FAST_MODULES = frozenset({
    "test_alert_health",
    "test_code_health",
    "test_provider_health",
    "test_hpc_config_smoke",
    "test_multi_model_plugin_smoke",
    "test_plugin_correlation_smoke",
    "test_contracts",
    "test_route_coverage",
    "test_api_wiring",
})
INTEGRATION_TOKENS = ("_routes", "_api", "_e2e", "_pg", "_wiring", "_integration")


def _environment_modules() -> set[str]:
    manifest = json.loads(SUITES.read_text(encoding="utf-8"))
    modules = set()
    for entry in manifest.get("env_gated") or []:
        path = str(entry.get("file") or "")
        if path.startswith("tests/") and path.endswith(".py"):
            modules.add(Path(path).stem)
    return modules


def _classify_modules() -> dict[str, str]:
    env_modules = _environment_modules()
    modules = {}
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        stem = path.stem
        if stem in COLDSTART_MODULES:
            layer = "coldstart_smoke"
        elif stem in SMOKE_FAST_MODULES:
            layer = "smoke_fast"
        elif stem in env_modules or any(token in stem for token in INTEGRATION_TOKENS):
            layer = "integration"
        else:
            layer = DEFAULT_LAYER
        modules[stem] = layer
    return modules


def _manifest() -> dict:
    return {
        "schema": "scipal.test_layers.v1",
        "default_layer": DEFAULT_LAYER,
        "layers": LAYERS,
        "modules": _classify_modules(),
    }


def _write() -> int:
    MANIFEST.write_text(json.dumps(_manifest(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"TEST_LAYERS_WRITTEN {MANIFEST}")
    return _check()


def _check() -> int:
    if not MANIFEST.is_file():
        print(f"TEST_LAYERS_FAILED missing {MANIFEST}")
        return 1
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    errors = []
    if manifest.get("schema") != "scipal.test_layers.v1":
        errors.append("unsupported schema")
    if manifest.get("default_layer") != DEFAULT_LAYER:
        errors.append("default_layer must be unit")
    if set(manifest.get("layers") or {}) != set(LAYERS):
        errors.append("layer definitions do not match canonical layer set")
    current = _classify_modules()
    recorded = manifest.get("modules") or {}
    missing = sorted(set(current) - set(recorded))
    extra = sorted(set(recorded) - set(current))
    if missing:
        errors.append(f"{len(missing)} test modules missing from manifest: {missing[:5]}")
    if extra:
        errors.append(f"{len(extra)} manifest modules no longer exist: {extra[:5]}")
    for module in sorted(set(current) & set(recorded)):
        if current[module] != recorded[module]:
            errors.append(f"layer mismatch for {module}: {recorded[module]} != {current[module]}")
    if errors:
        for error in errors:
            print(f"TEST_LAYERS_FAILED {error}")
        return 1
    counts = {}
    for layer in sorted(set(recorded.values())):
        counts[layer] = sum(1 for value in recorded.values() if value == layer)
    print(f"TEST_LAYERS_OK modules={len(recorded)} layers={counts}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        return _write()
    return _check()


if __name__ == "__main__":
    raise SystemExit(main())
