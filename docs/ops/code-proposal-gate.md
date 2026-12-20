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
