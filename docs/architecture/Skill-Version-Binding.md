# Skill Version Binding (E7)

`services/runtime/skill_versioning.py` turns an approved skill version into an
immutable execution snapshot and binds it to the analysis manifest.

## Snapshot

```text
skill_id / version
tool_id / tool_version
skill_kind
rule + rule_hash
source_episode_ids / evidence_refs
status / approved_by / approved_at
snapshot_hash
```

Snapshots require `status=approved`. Candidate, rejected and superseded
versions cannot be attached to an execution.

## Upgrade flow

```text
propose version -> build_upgrade_proposal(previous, candidate)
-> diff (added/removed/changed keys + tool changes)
-> requires_human=True, status=pending_confirmation
-> human review in ToolInspectionMemoryStore
-> approved snapshot
```

Existing versions remain in `bio_tool_inspection_skills`; version numbers are
immutable and older approved versions can still be referenced.

## Execution binding

`create_bio_run` accepts `skill_refs: [{skill_id, version}]`; it resolves each
ref through `ToolInspectionMemoryStore.get_skill`, requires approved status
and matching `tool_id`/`tool_version`, then attaches the snapshots under
`planned_json.analysis_manifest.skills`.
