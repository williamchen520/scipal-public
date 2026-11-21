# Codegraph Binding Plan

> Status: P1 implemented; P2/P3 deferred.
> Scope: static declared bindings, not runtime calls.

## Current codegraph

```text
import-map      AST imports
route-flow      route -> direct service imports -> SQL literals
binding-map     config / registry / decorator / env declarations
```

## P1 — declared bindings (DONE)

Extract:

```text
pyproject.toml entry points
JSON config module/handler/tool/class/plugin/factory
register*() calls
@mcp.tool / @register / @inject
SCIPAL_* env reads
```

Artifacts:

```text
docs/architecture/generated/binding-map.json
docs/architecture/generated/binding-map.md
```

Limits:

```text
YAML config not parsed
dynamic importlib/getattr not resolved
runtime calls not observed
```

## P2 — boundary runtime trace (TODO)

Instrument only boundaries:

```text
HTTP route
MCP tool
service entry
DB call
```

Emit:

```text
trace_id / span_id / parent
route / tool / service
duration / error
```

Then add `runtime_call` edges with `observed_count`.

## P3 — dynamic dispatch (TODO)

```text
importlib
getattr
entry_points
```

Resolve when possible; otherwise mark `unresolved_dynamic`.

## Query targets

```text
static binding but never observed -> dead plugin / dead route
runtime edge but no static binding -> dynamic dispatch gap
```

## Non-goals

```text
full function call graph
guessing dynamic dispatch
replacing runtime tracing with static analysis
```
