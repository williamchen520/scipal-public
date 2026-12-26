# Analysis Manifest (E1)

`services/provenance/analysis_manifest.py` provides one signed execution
provenance record for formal Bio runs:

```text
schema_version = analysis-manifest/v1
manifest_id / run_id / workspace_id / experiment_id
code_version
tool_versions[]
tool_contract{contract_id, contract_hash}
database_versions{}
parameters{}
random_seed
input_hashes[]
artifact_refs[]
skills[] (approved skill snapshots with version/rule_hash/snapshot_hash)
digests{code, environment, evidence, image}
environment_snapshot{runtime_digest, tool_version}
parameter_set{parameter_set_id, parameter_version}
manifest_hash
signature
```

The manifest is created automatically in `create_bio_run` and persisted inside
`experiment_runs.planned_json.analysis_manifest`. It is linked to the existing
tool contract, input artifact refs and release digest chain.

When a Bio run completes, `_finalize_run_if_complete` attaches output artifact
refs and writes the final manifest hash into the completion event.

## Hash and signature

```text
manifest_hash = sha256: canonical JSON without manifest_hash/signature
signature = hmac-sha256 using SCIPAL_ANALYSIS_MANIFEST_KEY
```

If the signing key is not configured, the manifest still has a content hash
but no signature; signature verification then requires the configured key.
`verify_analysis_manifest()` detects parameter tampering.
