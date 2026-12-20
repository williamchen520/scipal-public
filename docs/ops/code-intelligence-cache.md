# Code Intelligence Cache (C11)

`code_rag.index_cache` provides content-addressed parse caching and
snapshot-aware Code Intelligence/cache reuse.

```python
from code_rag.index_cache import CodeIntelligenceCache

cache = CodeIntelligenceCache()
tools = cache.get(".", snapshot_id="snap_demo", commit="abc123")
context = cache.context(tools, ["run"], budget_tokens=800)
```

## Cache layers

```text
ParseCache
  key = language + path + content sha256
  unchanged files reuse parser output
  changed files miss and rebuild only that parse

CodeIntelligenceCache
  key = root + file fingerprint + language + snapshot + commit
  fingerprint changes invalidate the graph object

context cache
  key = snapshot + profile_digest + symbols + token/char budget
```

## Invalidation

```text
Modify any package file -> new file fingerprint -> new CodeIntelligence
unchanged file parses are reused through ParseCache
explicit cache.invalidate(root) clears root-scoped entries
```

Cache entries never omit snapshot, version or content fingerprint from the
key; stale evidence is not returned.
