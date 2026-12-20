# Code Intelligence Tools (C2)

`code_rag.code_intelligence.CodeIntelligence` is the read-only tool gateway for
PackageProfile + PackageGraph. It is model-independent: any provider can call
the same tools.

```python
from code_rag.code_intelligence import CodeIntelligence

tools = CodeIntelligence(
    ".", language="auto", snapshot_id="snap_demo", commit="abc123",
)
tools.invoke("symbol_search", query="run")
tools.invoke("symbol_context", symbol="run")
```

## Tool catalog

```text
package_profile
package_tree
symbol_search
symbol_context
callers
callees
public_api
test_map
dependency_graph
refactor_impact
package_diff
```

## Bounded context

```text
symbol_search snippets are capped at 1200 chars
symbol_context is capped by max_chars
compose_context accepts budget_tokens and truncates
every response carries snapshot/version/commit evidence
```

`invoke()` rejects unknown tools, including attempts to request whole-package
source.
