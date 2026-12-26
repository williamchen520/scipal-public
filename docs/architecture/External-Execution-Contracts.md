# External Execution API and Data Contracts (E11)

## Execution API

`services/runtime/execution_api_contract.py` defines versioned external
execution envelopes.

Request:

```text
api_version / workspace_id / run_id / idempotency_key
site_id / tool / parameters / output_contract / trace_id / priority
inputs[contract]
```

Response:

```text
api_version / run_id / status / receipt
artifacts / trace_id / error
```

Supported version:

```text
execution-api/v1
aliases: v1 / 1
```

Unknown major versions fail with `unsupported_api_version`. Legacy requests
without `api_version` are migrated to `execution-api/v1` by
`migrate_request()`.

## Data contracts

`services/runtime/data_contracts.py` provides JSON Schema contracts for:

```text
bam / vcf / anndata / seurat
```

Common fields:

```text
contract_version / format / uri / checksum
media_type / size_bytes / metadata / artifact_id
```

Format metadata examples:

```text
bam     reference, sort_order
vcf     genome_build, sample_count
anndata n_obs, n_vars
seurat  assay, n_cells
```

Checksums must be `sha256:...`. Compatible major-1 contracts migrate to the
current schema version. Data files are checked before execution:

```text
bam     gzip BAM\1 stream
vcf     ##fileformat=VCF header (plain or .gz)
anndata HDF5 magic and .h5ad extension
seurat  .rds gzip or .h5seurat HDF5
```

Bad headers or unsupported formats fail with `invalid_data_file` /
`unsupported_data_format` before execution.
