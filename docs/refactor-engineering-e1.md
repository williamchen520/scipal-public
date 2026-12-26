# Refactor: E1 Analysis Manifest

[OVERWRITE_ALLOW]

## Why

The code capability already carried artifact manifests, audit events and
code/parameter/environment/evidence digests, but formal Bio runs had no single
provenance record that could be verified as one unit.

## Implementation

```text
services/provenance/analysis_manifest.py
  unified Analysis Manifest schema
  canonical JSON and content hash
  optional HMAC signature
  tamper verification
  finalization helper for output artifact refs

services/experiments/bio_runs.py
  create_bio_run stores analysis_manifest in planned_json

services/runtime/bio_steps.py
  run completion attaches output artifact refs and records manifest hash

tests
  planned manifest presence
  signature tamper detection
  finalization artifact projection
```

## Compatibility

```text
existing planned_json keys remain unchanged
manifest is additive under analysis_manifest
existing artifact/audit/ToolContract records remain the source stores
unsigned local manifests remain hash-verifiable
```
