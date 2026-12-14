# Mutation Drill (C-05)

Quarterly exercise of the detection net itself.

## Rules

```text
isolated throwaway branch, never merged
no shared database
no production configuration
abort if the mutation escapes the sandbox
```

## Procedure

1. Pick scenarios from `mutation-drill.json`.
2. Inject one mutation at a time on the isolated branch.
3. Run all layers: rule gates, contract checks, golden replay, invariants, tests.
4. Record which layer caught it in the drill report.
5. A miss produces a rule proposal or a retirement candidate; never patch mainline.
6. Delete the branch.

## Success criterion

At least 3 of the 4 expected layers catch the injected bug; otherwise the drill
is a finding, not a pass.

## Boundary

This repository currently ships the validated plan and procedure only. No
mutation is injected by CI. Actual drills are manual until C-02 has real golden
flows.
