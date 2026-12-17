"""P0.11 offline multi-model plugin binding smoke."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from plugins.sdk import load_manifest  # noqa: E402
from services.llm.plugin_binding import create_plugin_gateway  # noqa: E402
from services.plugins import PluginRegistry  # noqa: E402

FAKE_ENV = {
    "SCIPAL_LLM_API_KEY": "lit-secret",
    "SCIPAL_BIO_MODEL_API_KEY": "bio-secret",
    "SCIPAL_ECHO_MODEL_API_KEY": "echo-secret",
    "SCIPAL_LLM_BASE_URL": "https://lit.example/v1",
    "SCIPAL_LLM_HOST": "http://lit-ollama:11434",
}


def run_smoke() -> dict[str, Any]:
    registry = PluginRegistry().load()
    manifests = {
        "literature": registry.get("claim-verifier-nli"),
        "bio": load_manifest(Path("plugins/bayes_lab/plugin.toml")),
        "test": registry.get("echo"),
    }
    gateways = {
        label: create_plugin_gateway(manifest, environ=FAKE_ENV)
        for label, manifest in manifests.items()
    }
    bindings = [manifest.model_binding for manifest in manifests.values()]
    checks = {
        "distinct_provider_model": len(
            {(gateway.provider, gateway.model) for gateway in gateways.values()}
        ) == 3,
        "distinct_key_refs": len(
            {binding.get("api_key_ref") for binding in bindings}
        ) == 3,
        "distinct_resolved_keys": len(
            {gateway.client.api_key for gateway in gateways.values()}
        ) == 3,
        "separate_clients": len(
            {id(gateway.client) for gateway in gateways.values()}
        ) == 3,
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "plugins": {
            label: {
                "provider": gateway.provider,
                "model": gateway.model,
                "key_ref": manifest.model_binding.get("api_key_ref", ""),
            }
            for label, (manifest, gateway) in (
                (label, (manifests[label], gateways[label]))
                for label in manifests
            )
        },
        "key_values_exposed": False,
    }


def main() -> int:
    report = run_smoke()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
