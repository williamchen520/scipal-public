# Sandbox Provenance

## Purpose

A code execution result must be traceable to:

```text
code source snapshot / commit
sandbox image
proposal content
produced artifacts
```

Without this, a passed test can be detached from the code that produced it.

## Result shape

`run_sandbox` adds:

```json
{
  "provenance": {
    "proposal_sha256": "...",
    "image": "scipal-app:latest",
    "image_id": "sha256:...",
    "artifacts_sha256": "..."
  }
}
```

`services/scheduler/sandbox.py` adds:

```json
{
  "source": {
    "library_id": "...",
    "snapshot_id": "...",
    "commit": "..."
  },
  "environment": {
    "image": "...",
    "image_id": "...",
    "network": "none",
    "workspace": "read-only",
    "test_module": "..."
  },
  "environment_hash": "..."
}
```

## Canonical hashing

`proposal_sha256`:

```text
sorted [{path, content}]
  -> JSON sort_keys / compact separators
  -> SHA-256
```

`artifacts_sha256`:

```text
sorted [{path, sha256}]
  -> JSON sort_keys / compact separators
  -> SHA-256
```

Order of input files/artifacts does not change the hash.

## Boundary

```text
image_id = Docker image identity
proposal_sha256 = submitted code identity
artifacts_sha256 = produced file set identity
source.commit/snapshot = scipal_code provenance
```

The worker stores the whole envelope in `agent_tasks.result_json`.
A future artifact manifest can use:

```text
artifact_manifest.content_hash = artifacts_sha256
artifact_manifest.environment_hash = environment_hash
artifact_manifest.source_evidence_ids = task/evidence refs
```

## Rules

```text
1. Do not report a sandbox pass without image_id and proposal_sha256.
2. Do not copy artifacts without keeping artifacts_sha256.
3. Do not treat sandbox output as trusted code; it is a test result.
4. scipal-code snapshot/commit is metadata, not a mutable working tree.
```
