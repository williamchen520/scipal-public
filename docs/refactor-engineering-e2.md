# Refactor: E2 Plugin Lifecycle and Marketplace Compatibility

[OVERWRITE_ALLOW]

## Why

Plugin manifests already had ports, schemas, effect metadata, model bindings
and discovery, but lacked lifecycle status, dependency constraints,
compatibility reporting and explicit permission declarations for marketplace
use.

## Implementation

```text
services/plugins/contracts.py
  lifecycle states
  dependency entries with version constraints
  permission declarations
  version matcher

services/plugins/registry.py
  dependency validation and cycle detection
  retired/candidate load gating
  include_retired list option
  compatibility_matrix()

tests/test_plugin_manifest_registry.py
  lifecycle/permission validation
  dependency resolution and compatibility matrix
  missing/mismatched/cyclic dependency rejection
  retired plugin exclusion and load rejection
```

## Compatibility

```text
existing manifests default to status=active, no dependencies, all permissions false
legacy PluginRegistry().list_plugins() still returns all plugins by default
only retired/candidate adapters are blocked from loading
```
