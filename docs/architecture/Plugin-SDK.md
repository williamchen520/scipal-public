# Plugin SDK Quickstart and Debugging Guide

SciPal has two plugin surfaces. They share the same governance boundary:
plugins never receive service objects or authority gates directly.

## 1. Manifest plugin (recommended for new tools)

Files:

```text
plugins/ports/<port>.json
plugins/manifests/<plugin>.yaml
plugins/adapters/<plugin>.py
```

Copy the template from `docs/examples/plugin-sdk/`:

```text
docs/examples/plugin-sdk/manifest.yaml
docs/examples/plugin-sdk/port.json
docs/examples/plugin-sdk/adapter.py
```

Or scaffold the same SDK layout directly:

```bash
python scripts/new_plugin.py --id my_tool
```

The SDK scaffold writes `plugins/manifests/my_tool.yaml`,
`plugins/ports/my_tool.json` and `plugins/adapters/my_tool.py` with
`status: candidate`; review it before changing the lifecycle state. The SDK
layout is the default; `--sdk` remains accepted as an explicit alias.

Template fields:

```yaml
id: hello_tool
port: hello
version: 0.1.0
entrypoint: plugins.adapters.hello_tool:HelloTool
license: AGPL-3.0-only
kind: tool
data_scopes: [public]
status: active
permissions:
  network: false
  read_files: false
  write_files: false
  secrets: false
```

The port file owns input/output JSON Schema. The adapter is a small class with
`run(payload) -> output`; SciPal validates both schemas in `PluginRunner`.

Lifecycle and dependencies (E2):

```text
status: candidate | active | deprecated | retired
depends_on:
  - plugin_id: another_plugin
    version: ">=0.1.0,<1.0.0"
```

Check and run:

```bash
python scripts/check_plugins.py
python -m unittest tests.test_plugin_manifest_registry
```

## 2. Flask plugin scaffold (legacy/local UI extension)

```bash
python scripts/new_plugin.py --legacy --id my_plugin
```

This creates `plugins/my_plugin/plugin.toml`, `plugin.py`, `__init__.py`.
The legacy scaffold is disabled by default (`enabled = false`); its
`register(ctx)` function returns a Flask Blueprint. Use this only for legacy
local UI extensions.

Boundary rules:

```text
allowed: flask, standard library, numpy, plugins.api, own package
forbidden: services.* / routes.* / code_rag.* / build_db.* / mcp_server.*
```

## 3. Debug checklist

```text
1. manifest/port/adapter paths match entrypoint
2. input_schema and output_schema reject bad payloads
3. enabled=false until review
4. data_scopes, effect_class, idempotency/cancel fields are explicit
5. dependency versions resolve and no cycle exists
6. plugin run audit event is written
7. decision trace explains tool, backend, parameter and approval choices
```

Error classes:

```text
ManifestError -> invalid manifest/port/dependency
PluginNotFound -> unknown plugin or port
PluginExecutionError -> invalid input/output or adapter failure
```

## 4. Decision Trace

Use `services.runtime.decision_trace.DecisionTraceBuilder` in the calling
service/orchestrator. Do not store raw secrets in reasons or parameters;
`add_parameter(..., sensitive=True)` redacts them. See
[Decision-Trace.md](Decision-Trace.md) and
[decision-trace.example.json](../examples/decision-trace.example.json).
