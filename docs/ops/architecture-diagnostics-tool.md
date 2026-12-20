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

## BioCode capability

```python
capability = BioCodeCapability.from_dict({
    "can_check_architecture": True,
    "diagnostic_providers": ["archify_artifact"],
})
```

`ToolCodeAuthoringProvider` passes its `CodeIntelligence` diagnostics into
`CodeAnalysis` and `CodeProposal` via the `architecture_diagnostics` field.
The capability flags record that the agent may request architecture
diagnostics; they do not grant write, test, approval, or execution rights.

The default `bio_code_author` worker still uses `LocalCodeAuthoringProvider`
and does not automatically receive a diagnostics provider. A worker task may
opt in with:

```json
{
  "base_snapshot": "snap_demo",
  "base_commit": "abc123",
  "architecture_diagnostics_artifact": "artifacts/archify-pilot/findings.json"
}
```

The worker validates the artifact path, binds it to `base_snapshot`/`base_commit`,
and passes a diagnostics callable to the local provider. DSH providers reject
this option explicitly; they keep their own tool boundary.

## Status

```text
A0 provider protocol / normalization / fake provider  done
A1 CodeIntelligence read-only tool                  done
A2 BioCodeCapability / provider exposure            done
A2.1 explicit worker diagnostics artifact wiring    done
A3 live Archify adapter (feature flag)              done
```

## Live adapter

```python
from code_rag.architecture_diagnostics import live_archify_provider_from_env

provider = live_archify_provider_from_env(
    repo_root, archify_root, "config/archify.config.json",
)
```

`SCIPAL_ARCHIFY_LIVE=1` is required; otherwise the factory returns `None`.
`LiveArchifyDiagnosticsProvider` is also disabled by default when instantiated
directly. It verifies the pinned Archify commit, optionally binds a source
commit, uses a bounded 180s timeout, writes nothing into the source tree, and
does not execute analyzed code. Node 18+ and a pinned checkout remain required.

The `bio_code_author` default worker is still artifact-based; live provider
wiring into the worker is not enabled automatically.

The tool does not write code, execute tests, approve changes, or modify the
Archify baseline. `baseline` is carried in the contract; review-based filtering
is future work. Archify remains a Node sidecar and is not a default runtime
dependency.
