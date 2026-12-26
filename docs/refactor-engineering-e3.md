# Refactor: E3 Execution Backend and Peripheral Device Contract

[OVERWRITE_ALLOW]

## Why

Bio runs had `BioRunnerPort` methods and separate local/Nextflow/HPC
implementations, while execution sites already declared `runner_kind` and
capabilities. There was no small common backend registry/error envelope and no
single device-facing contract.

## Implementation

```text
services/runtime/execution_backend.py
  BackendCapabilities
  ExecutionBackend protocol
  RunnerExecutionBackend adapter
  LocalExecutionBackend
  NextflowExecutionBackend
  ExecutionBackendRegistry
  PeripheralDeviceContract
  normalized error classification

tests/test_execution_sites.py
  local submit/status/collect
  not_ready and nextflow capability checks
  registry resolution and no_matching_backend
  peripheral device contract from ExecutionSite
```

## Compatibility

```text
existing BioRunnerPort signatures unchanged
existing SiteRegistry/ExecutionSite registration unchanged
existing HpcBioRunner and SiteRunner paths unchanged
backend adapter is additive and can wrap current runners
```
