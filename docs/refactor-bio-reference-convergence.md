# Refactor: P1-4 — converge the Bio reference surface

[OVERWRITE_ALLOW]

## Why

`services/agents/reference` was a parallel-looking Bio surface. The built-in
agents were actually production adapters, and the Scanpy adapters already
delegate execution to `services/runtime` (the single execution engine).

The package name suggested a second implementation living beside runtime.

## Implementation

```text
services/agents/reference/ -> services/agents/builtin_agents/
  package docstring now identifies production built-in Bio adapters
  builtin.py imports the builtin_agents package
  scripts and tests updated
  runtime-action inventory source paths updated
  Bio boundary table now records the converged production surface
```

The thin Scanpy adapters remain at the AgentRegistry boundary; execution still
delegates to `services/runtime/scanpy_runner.py`. There is no second Scanpy
execution implementation in `services/agents`.

## Verification

```text
agent vertical tests: 25 tests, OK
local CI --skip-tests: LOCAL_CI_OK
```
