# Refactor: E7 Skill Version Binding to Execution Records

[OVERWRITE_ALLOW]

## Why

Tool-inspection skills were versioned and human-approved, but execution
records had no snapshot or hash binding to the exact skill version used.

## Implementation

```text
services/runtime/skill_versioning.py
  approved skill snapshots and hashes
  upgrade proposal/diff
  explicit skill_refs resolution

services/runtime/tool_inspection_memory.py
  get_skill(workspace_id, skill_id, version)

services/experiments/bio_runs.py
  resolve skill_refs when creating a Bio run
  attach skills to planned_json.analysis_manifest

services/provenance/analysis_manifest.py
  skills field in analysis-manifest/v1

tests/test_tool_inspection_memory.py
tests/test_bio_run_workflow_contract.py
```

## Boundaries

```text
unapproved skill cannot execute
skill tool mismatch is rejected
skill snapshots are additive and hash-verifiable
old skill versions remain read-only historical records
```
