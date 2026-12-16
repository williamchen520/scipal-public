# Refactor: code MCP server → code HTTP API

> Date: 2026-12-16
> Change: `mcp_server/code_server.py` partial rewrite (22% deletion of a tested stock module)
> Reason: remove direct `code_rag`/`psycopg` imports and DB DSN access from the DSH-facing MCP server.

## What changed

- `code_search`, `code_status`, `code_context`, and `code_trace` now call the independent code-rag HTTP service through `SCIPAL_CODE_API_URL` (default `http://127.0.0.1:5010`).
- Requests send `X-SCIPAL-Internal-Token` and, when configured, `X-SCIPAL-Workspace-Id`.
- `SCIPAL_INTERNAL_TOKEN` is required; missing token fails explicitly.
- `SCIPAL_CODE_ENV_FILE` is no longer loaded by this MCP server; the safe API env loader is used.
- `code_rag` imports and `psycopg` usage were removed from this file.

## Compatibility and tests

- Tool names and inputs remain unchanged: `code_search`, `code_status`, `code_context`, `code_trace`, plus the existing RAG plan/query tools.
- Existing tests `tests/test_mcp_rag_tools.py` are preserved and expanded.
- New tests verify:
  - code search/status use the HTTP API;
  - missing internal token fails;
  - code_server has no `psycopg`/`code_rag`/`SCIPAL_CODE_DSN` references.
- `scripts/dsh_bridge_smoke.py` strict run still passes.
- Full suite: 2420 tests, 0 failure + 8 pre-existing environment errors.

## Risk

The code-rag service (port 5010) must be running for code tools to work. Existing `SCIPAL_CODE_API_URL` routing already exists in `routes/code_libraries.py`; this change makes the MCP server use the same HTTP boundary instead of reading the code DB directly.

[OVERWRITE_ALLOW]
