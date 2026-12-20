# ActionUnit Decision — 2026-12-20

## Decision

ActionUnit remains a projection of the workflow contract. The project will not
introduce an independent `ActionUnit` table or a separate version lifecycle at
this time.

```text
source of truth: workflow contract
unit identity:   contract_hash:node_id
version:         contract_hash
execution record: BioStep / BioRun
```

## Context

The ActionUnit report requirement is already covered by:

```text
workflow contract validation
contract_hash version
action_units(contract) adapter
checkpoint / gate policy
BioStep execution records
human approval and audit events
```

There is currently no independent multi-agent orchestration requirement that
needs a mutable ActionUnit lifecycle outside a workflow contract. Adding a
second source of truth would duplicate validation, versioning and checkpoint
rules.

## Revisit Trigger

Re-evaluate this decision when one of the following becomes a concrete
requirement:

```text
ActionUnits can be created or versioned independently of a workflow contract
the same ActionUnit is reused across contracts with independent lifecycle state
multi-agent orchestration needs to retract or mutate an approved unit
a dedicated execution model is required without BioRun / BioStep
```

At that point, add an independent ActionUnit table/version model and keep the
current adapter as a compatibility projection.

## Consequences

```text
no new migration or table
ActionUnit identity changes when the contract changes by design
ActionUnit is not an independently addressable mutable entity
existing workflow contract and BioStep audit chain remain authoritative
```
