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
api_version / run_id / external_run_id / correlation_id / trace_id
status / receipt / artifacts / error
```

Supported version:

```text
execution-api/v1
aliases: v1 / 1
```

Unknown major versions fail with `unsupported_api_version`. Legacy requests
without `api_version` are migrated to `execution-api/v1` by
`migrate_request()`.

## Production entry point

The authenticated Bio run endpoint accepts the external envelope:

```text
POST /api/bio/runs
body: execution-api/v1 request
```

`services.runtime.external_execution.adapt_execution_request()` validates the
envelope and data contracts, requires the request workspace to match the
authenticated workspace, requires `tool.tool_id`/`tool.tool_version` (or
top-level equivalents), and maps input contracts to run artifact refs. The
existing legacy Bio run payload remains supported on the same route.

The success response for an external request includes:

```text
api_version / run_id / external_run_id / correlation_id / trace_id / status / receipt
```

`run_id` is the SciPal execution id. The request's `run_id` is an external
client identifier: it is echoed as `external_run_id` and carried into the Bio
run as `correlation_id`. The internal run id and external request id are
therefore distinct but linked for audit and retries.
The optional request `trace_id` is echoed as `trace_id` so external callers
can correlate the receipt with their own tracing system.

`priority` and `output_contract` are reserved fields in `execution-api/v1`.
Non-empty values are rejected with `unsupported_execution_field` rather than
silently ignored; they are not mapped to BioRun scheduling or output metadata
until a later API version defines that behavior.

The endpoint keeps the existing session/workspace authorization and Bio run
admission/audit path; it does not introduce a second execution store.
Execution API validation failures return a structured `code` such as
`unsupported_api_version`, `workspace_mismatch`, `tool_required` or
`invalid_data_contract`; workspace mismatch uses HTTP 403, other validation
errors use HTTP 400.
Successful responses are validated against the response schema. The status
enum follows BioRun lifecycle states, including `paused` and `waiting_human`.

## MCP entry

The scheduler MCP server exposes the same submission path:

```text
scipal-scheduler / execution_submit
input: request_json containing an execution-api/v1 request
```

It requires `api_version`, forwards to `POST /api/bio/runs`, and is declared in
the DSH boundary as a write tool.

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
