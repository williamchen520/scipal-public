# Capability contracts

Capability contracts describe what a capability must guarantee across
identities, entrypoints, resources and actions. They extend the existing
`contract/` directory; `contract/spec.json` remains the structural/SDD contract
and `scripts/check_spec_trace.py` remains its traceability check.

## Files

| File | Purpose |
|---|---|
| `contract/capabilities/*.json` | One machine-readable contract per capability |
| `scripts/check_contract_trace.py` | Validate contract fields, implementation paths and test bindings |

## Required fields

| Field | Meaning |
|---|---|
| `schema_version` | Must be `1` |
| `id` | Stable capability id, e.g. `auth.workspace_write` |
| `title` / `owner` / `status` | Human-readable ownership and lifecycle (`active`/`draft`/`deprecated`) |
| `identities` | Supported principal kinds |
| `entrypoints` | Product entrypoints (HTTP, MCP, desktop session, legacy frontend, ...) |
| `resources` / `actions` | Resource and action vocabulary covered by this capability |
| `routes` | Optional list of `{"method", "endpoint"}` covered by this capability; validated against the route manifest by `scripts/check_route_matrix.py` |
| `invariants` | Clause list; each clause has `id`, `statement`, `denial`, `implementation`, `tests` |
| `non_goals` | Explicitly excluded behaviour |
| `defaults` | Security/config defaults and precedence relevant to the capability |
| `migration` | Migration/rollback notes, or `null` |

Every invariant must have at least one real test reference in the form
`tests/<file>.py::Class.method` (or `tests/<file>.py::function`). Every
implementation path and test method is verified by the checker.

## Run

```powershell
python scripts\check_contract_trace.py --check
```

## Boundaries

- This is not a second SDD/HITL contract system; it sits beside
  `contract/spec.json` and `contract/hitl.spec.json` and adds capability-level
  invariants.
- Existing legacy route shapes are not silently treated as compliant; the
  contract records the target invariants and the tests that prove them.
- A clause without a test, or a test/file that does not exist, fails the
  checker. `scripts/local_ci.py` runs this check before the unit-test step.
- Uncovered routes are recorded in
  `docs/security/capability-route-coverage-baseline.json`; new uncovered routes
  fail the route-matrix check until a capability contract covers them (or the
  baseline is deliberately updated under human review).
