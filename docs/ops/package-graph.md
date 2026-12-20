# PackageGraph v0

`code_rag.package_graph.build_package_graph()` builds a deterministic static
package graph from a local package root.

```python
from code_rag.package_graph import build_package_graph

graph = build_package_graph(
    ".", language="auto", snapshot_id="snap_demo", commit="abc123",
)
payload = graph.to_dict()
```

## Nodes and edges

```text
nodes
  package files, functions/classes, R functions, Nextflow processes/workflows
  is_public / is_test / snapshot_id

edges
  contains
  imports (Python, resolved through local modules)
  calls (Python, resolved through symbols and imports)
```

## Queries

```python
graph.callers("run")
graph.callees("run")
graph.tests_for("run")
graph.public_api
```

## Boundaries

```text
no LLM
no database write
no source text in the graph payload
edges carry source/confidence/path/line/snapshot evidence
runtime trace edges are intended to be merged by the C5 sandbox step
```
