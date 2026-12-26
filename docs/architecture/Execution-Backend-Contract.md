# Execution Backend Contract (E3)

`services/runtime/execution_backend.py` provides the common backend envelope
around the existing `BioRunnerPort` implementations.

## Backend interface

```text
kind
capabilities() -> BackendCapabilities
submit(request)
status(runner_job_id)
collect(runner_job_id)
cancel(runner_job_id)
```

`RunnerExecutionBackend` delegates to the existing runners and normalizes
errors to `ExecutionBackendError(code)`:

```text
job_not_found
not_ready
invalid_request
unknown_outcome
backend_error
```

Built-in adapters:

```text
LocalExecutionBackend       Fixture/local runner
NextflowExecutionBackend    NextflowBioRunner
```

HPC/SLURM/TES remain existing runner implementations behind the same
`BioRunnerPort` shape; their backend registration is additive.

## Peripheral device contract

`PeripheralDeviceContract.from_site(...)` turns the existing registered
`ExecutionSite` metadata into a device-facing contract:

```text
site_id / workspace_id / runner_kind / status
capabilities
allowed_tool_ids
allowed_data_classes
data_mounts
egress_policy
```

The contract exposes `supports_tool()` and `accepts_data_class()` and a
`requirements()` hint for device-capability resolution. Device registration
continues to use `SiteRegistry`; E3 only normalizes the execution-facing
contract.

## Backend registry

`ExecutionBackendRegistry` registers backends by `kind`, resolves by
`runner_kind` and capabilities, and rejects unmatched requirements with
`no_matching_backend`.
