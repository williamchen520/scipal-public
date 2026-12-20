# Architecture Diagnostics Tool (A0/A1)

Read-only architecture diagnostics are exposed through
`CodeIntelligence.architecture_diagnostics`. Archify remains an optional
diagnostics provider; the default tool returns `available: false` when no
provider is configured.

## Tool

```python
tools = CodeIntelligence(
    root, snapshot_id="snap_demo", commit="abc123",
    diagnostics=SnapshotArtifactDiagnosticsProvider(
        "artifacts/archify-pilot/findings.json",
        snapshot_id="snap_demo", commit="abc123",
    ),
)
diagnostics = tools.architecture_diagnostics(scope="package", top_k=10)
```

Returned fields:

```text
available
snapshot_id / commit
scope / baseline
analysis (config digest, rule versions, coverage)
rules
summary
total_findings / boundary_findings
findings (id/code/severity/message/where/subject/evidence)
truncated
```

`top_k` is clamped to 1..20. Finding evidence is truncated to a bounded
preview; raw facts and full source are never included.

## Providers

```text
ArchitectureDiagnosticsProvider    protocol
FakeArchitectureDiagnosticsProvider in-memory contract tests
SnapshotArtifactDiagnosticsProvider  reads an Archify findings.json
```

`SnapshotArtifactDiagnosticsProvider` binds the artifact to its configured
snapshot and commit. A mismatch returns `available: false` with
`snapshot_mismatch` or `commit_mismatch`.

## Status

```text
A0 provider protocol / normalization / fake provider  done
A1 CodeIntelligence read-only tool                  done
A2 BioCodeCapability / agent tool exposure          not started
A3 live Archify adapter                            not started
```

The tool does not write code, execute tests, approve changes, or modify the
Archify baseline. `baseline` is carried in the contract; review-based filtering
is future work. Archify remains a Node sidecar and is not a default runtime
dependency.
