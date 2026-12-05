# SDD Change Classes

> Rule: human review stays; mechanical gates follow the change type.

## Classes

| Class | Paths | Gates |
|---|---|---|
| docs-only | plans, learning, ops, README | PR template, diff-check, docs links, human review |
| contract-docs | `docs/sdd/**`, `contract/**`, `spec_exec/**` | docs + contract compile/route checks |
| architecture-docs | `docs/architecture/**`, `docs/decisions/ADR-*.md`, `ARCHITECTURE.json` | docs + validate_arch + codegraph + boundaries |
| code | `services/**`, `routes/**`, `mcp_server/**`, `scripts/**`, `tests/**`, `packages/**`, `frontend/**`, `code_rag/**` | full suite |
| schema | `deploy/sql/**`, `deploy/migrations.lock.json` | full suite + migration guard |

Mixed PRs take the highest class that applies.

## Hard distinction

```text
普通文档         docs-only
SDD 契约文档     contract-docs
架构/北极星/MCP契约/ADR  architecture-docs
```

Architecture docs are **not** docs-only. They must run contract/architecture
checks and human review.

## CI behavior

`scripts/classify_changes.py` emits:

```text
docs_only
architecture_docs
contract_docs
code
schema
tests_required
```

`tests` job skips code tests for docs-only, but still reports success.
Architecture docs skip unit tests but still trigger arch-guard.

## Docs-only PR body

Use this in section 3:

```text
文档-only，无代码变更。
```

The PR template check accepts that instead of a benchmark table.

## Unknown paths

Paths not listed above are treated as `code`, not docs-only.
This prevents a new top-level directory from silently skipping tests.
