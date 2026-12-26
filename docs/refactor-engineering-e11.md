# Refactor: E11 External Execution API and Data Contracts

[OVERWRITE_ALLOW]

## Why

SciPal had Plugin/Port/ToolContract/Artifact manifests, but external callers
lacked a single versioned execution envelope and JSON Schema data contracts
for common omics formats.

## Implementation

```text
services/runtime/execution_api_contract.py
  execution-api/v1 request/response schemas
  version negotiation / legacy request migration
  input uniqueness + contract validation

services/runtime/data_contracts.py
  BAM/VCF/AnnData/Seurat JSON Schema descriptors
  format metadata validation
  major-1 version migration
  lightweight file-header validation

tests/test_contracts.py
  contract validation/migration
  execution request/response validation
  invalid data contract rejection
  bad file header rejection
```

## Compatibility

```text
unversioned legacy requests migrate to execution-api/v1
major-1 data contracts normalize to schema 1.1
unknown major versions fail before execution
```
