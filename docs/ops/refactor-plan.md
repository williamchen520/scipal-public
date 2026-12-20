# RefactorPlan v0

`code_rag.refactor_plan.build_refactor_plan()` produces a structured,
read-only plan from CodeIntelligence evidence.

```python
from code_rag.code_intelligence import CodeIntelligence
from code_rag.refactor_plan import build_refactor_plan

tools = CodeIntelligence(".", snapshot_id="snap_demo", commit="abc123")
plan = build_refactor_plan(
    tools, "split", source="src/pkg/core.py",
    parts={"src/pkg/run.py": ["run"], "src/pkg/helper.py": ["helper"]},
)
```

## Supported operations

```text
split
move
rename
delete
```

## Plan fields

```text
operation / status / source / target / symbols / parts
steps
affected_files
import_rewrites
manifest_changes
shim
tests
risks
requires_approval / writes_production
snapshot_id / commit / version / profile_digest
evidence
```

## Boundaries

```text
plan only; no production write
no LLM
no sandbox execution yet
compatibility shim and tests are part of the plan, not applied
C4 applies API compatibility and test gates
```

The plan is intentionally deterministic and can be reviewed before C4/C5
execution.
