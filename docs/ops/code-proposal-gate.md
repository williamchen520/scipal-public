# Code Proposal Gate

Models produce candidates; SciPal owns the deterministic gate. The gate never
executes proposed code and never approves promotion.

## Mandatory structural checks

```text
status must be proposed
files validation (safe path, allowed suffix, size, target_paths)
base_snapshot must match expected snapshot
citations must reference known evidence ids
code_digest must match the submitted files
```

A structural failure raises `CodeAuthoringError(code="proposal_gate_failed")`
in the `bio_code_author` worker before candidate creation.

## Optional checks

```python
evaluate_code_proposal(
    proposal,
    target_paths=...,
    expected_snapshot=...,
    profile=profile,          # BioCodeRules
    compatibility=result,     # Compatibility Gate
    tests=...,                # sandbox/test results
    golden=...,
)
```

Worker payload can opt into the same inputs explicitly:

```json
{
  "proposal_gate": {
    "package_root": "/path/to/base-package",
    "candidate_root": "/path/to/candidate-package",
    "tests": {"passed": true},
    "golden": {"matched": true},
    "compatibility": null
  }
}
```

`package_root` builds the before `PackageProfile`; when `candidate_root` is
provided, BioCodeRules runs on the candidate profile and the C4 Compatibility
Gate compares before/after with the supplied tests/golden. Without a candidate
root, BioCodeRules runs on the base profile. An explicit `compatibility` object
can be provided instead. The worker still does not execute sandbox tests;
`tests` and `golden` are caller-supplied results.

Test results only count toward `promotion_ready` when they carry a valid
sandbox HMAC attestation (`SCIPAL_SANDBOX_ATTESTATION_SECRET`), bind the
proposal digest through `provenance.proposal_sha256`, and report a passing
status. Unsigned or mismatch results are listed as pending `tests_attestation_required`
and do not promote. A signed failing result blocks the gate.

If a workspace candidate is created and the gate verified a signed test result,
the worker applies it through `CodeWorkspaceRegistry.record_test_attestation`.
This updates the candidate `test_status` and emits the existing
`code.derivation.test_attested` audit event.

## Human-approved sandbox execution

```json
{
  "workspace_id": "ws_demo",
  "proposal_gate": {
    "sandbox": {
      "approval_id": "appr_...",
      "test_module": "tests.test_core",
      "image": "scipal-app:latest",
      "language": "python",
      "timeout": 60
    }
  }
}
```

The worker requires a human approval bound to:

```text
action:        code.proposal.sandbox_execute
target_type:   code_proposal
target_id:     proposal_id
target_digest: proposal code_digest
```

It consumes the approval through `ApprovalRegistry.use`, calls the configured
sandbox worker (`SCIPAL_SANDBOX_URL`, `SCIPAL_SANDBOX_TOKEN`), and feeds the
signed result into the proposal gate as `tests`. `tests` and `sandbox` are
mutually exclusive. Without a valid human approval, sandbox is not started.

The result records:

```text
status: passed | failed
blocking / warnings / pending
promotion_ready
structural / bio_rules / compatibility / tests / golden
```

`promotion_ready` is false whenever BioCodeRules, compatibility, tests or
golden results are missing. Missing optional checks are listed in `pending`;
they do not block candidate creation in the current worker. Compatibility or
test failures do block; non-promotable compatibility is a warning.

## Worker flow

```text
provider.propose
  -> CodeProposal
  -> evaluate_code_proposal
  -> failed: reject before candidate creation
  -> passed: attach proposal_gate, optionally create CodeWorkspace candidate
  -> audit
```

The gate is not a sandbox and does not replace human review, freeze or
release. Archify diagnostics remain read-only evidence and are not a substitute
for this gate.

When a workspace is present, the worker records
`code.proposal_gate.evaluated` with gate status, blocking/pending items,
promotion_ready, BioCodeRules/compatibility status and test/golden flags.
Rejected proposals are audited before the gate error is raised.
