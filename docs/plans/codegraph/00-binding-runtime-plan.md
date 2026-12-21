# Codegraph Binding Plan

> Status: P1-P3 implemented; runtime trace and dynamic dispatch evidence reconciled 2026-12-21.
> Scope: static declared bindings, not runtime calls.

| Phase | Scope | Status |
|---|---|---|
| P1 | config / registry / decorator / env bindings | DONE |
| P2.1 | HTTP route + MCP tool trace | DONE |
| P2.2 | runtime-map aggregation | DONE |
| P2.3 | service / DB spans | DONE: import service + papers DB connect + SQL statement spans |
| P3 | dynamic dispatch resolution | DONE: importlib/getattr resolved, entry_points unresolved |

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

## P2 — boundary runtime trace (PARTIAL)

Done:

```text
HTTP route middleware -> JSONL
MCP tool forwarding -> JSONL
scripts/build_runtime_map.py -> runtime-map
```

Done:

```text
import.paper service span
papers.build_paper service span
db.papers.connect span
```

SQL statement spans are emitted by the pooled connection and cursor for
`execute` and `executemany`, with operation and truncated statement attributes.

Route and nested spans emit `trace_id`, `span_id` and `parent_span_id`; the
route span is the parent of request-scoped service/db spans.

Emit:

```text
trace_id / span_id / parent
route / tool / service
duration / error
```

`runtime_call` edges are aggregated by `trace_id` with `observed_count`;
route-to-service/db edges are emitted in `runtime-map.json` and rendered in
`runtime-map.md`.

## P3 — dynamic dispatch (DONE)

Resolved where literal:

```text
importlib.import_module("services.foo")
getattr(obj, "name")
```

Marked unresolved:

```text
dynamic module argument
dynamic attribute name
entry_points()
```


```text
importlib
getattr
entry_points
```

Resolve when possible; otherwise mark `unresolved_dynamic`.

## Rebuild reminder

`.githooks/pre-commit` and `.githooks/post-merge` call `scripts/remind_code_graph.py` when core modules/tracing change. Advisory only; CI still runs `export_code_graph.py --check`.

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
