# Refactor: P2-1 — split Bio routes and break the incident/step cycle

[OVERWRITE_ALLOW]
[BULK_CHANGE_APPROVED]

## Why

`routes/bio.py` contained all 95 Bio endpoints in one 1,491-line module.
`services/runtime/bio_incidents.py` and `bio_steps.py` also had a static
import cycle.

## Implementation

```text
routes/bio.py
  keeps shared context/error and the tool/run/site/operation routes
  delegates four route groups to separate modules

routes/bio_code_routes.py
  code workspaces, derivations, tool releases, approvals
routes/bio_case_routes.py
  cases, task graphs, reports, reviews, read models
routes/bio_step_routes.py
  steps, checkpoints, validation, sampling
routes/bio_governance_routes.py
  tool contracts, inspection memory, incidents, platform endpoints
```

Route groups register onto the existing `bio` blueprint so endpoint names
remain `bio.<handler>` and the architecture contract is unchanged.

Cycle break:

```text
bio_steps registers a step-registry factory with bio_incidents
bio_incidents no longer imports bio_steps
incident_worker imports bio_steps to ensure the factory is registered
bio incident/step cycle is removed from the import graph
```

## Verification

```text
bio route tests: 104 tests, OK
import cycles: 7 -> 6
routes/bio.py: 1491 -> 343 lines
full local gate: LOCAL_MERGE_GATE_OK
```
