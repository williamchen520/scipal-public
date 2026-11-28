# Engineering Governance Gates

> Date: 2026-11-28
> Status: v3, current CI / pre-commit / PR gates
> Principle: deterministic checks + human approval; gates do not enter Flask request paths

## 1. General rules

```text
A gate answers "may this have drifted"
It does not answer "is the scientific conclusion correct"
Science remains with humans and arbitration
```

Three bottom lines:

```text
1. no model self-certification
2. no AI self-merge
3. no Agent direct writes to other contexts
```

## 2. Levels

| Level | Behavior |
|---|---|
| OK | pass |
| WARN | warn, do not block |
| BLOCK | exit 1 |
| HUMAN | explicit human approval |

## 3. Current gates

| Gate | Script | Trigger | Behavior |
|---|---|---|---|
| change size | `precheck_change_size.py` | every commit | 300 WARN / 500 BLOCK |
| stock module | `precheck_stock_module.py` | overwrite tested module | 200 HIGH / partial rewrite BLOCK |
| SQL guard | `sql_guard.py` | SQL/migration | unauthorized schema/destructive BLOCK |
| architecture coupling | `guard.py` | route/service | illegal dependency BLOCK |
| route contract | `validate_arch.py` | ARCHITECTURE.json/routes | BLOCK |
| generated graph | `export_code_graph.py --check` | code graph | BLOCK |
| schema boundary | `schema_migration_guard.py` | SQL | unqualified legacy table BLOCK |
| contract duplicate | `contract_duplicate_guard.py` | capability | duplicate active contract BLOCK |
| capability | `capability_guard.py` | manifest | missing contract/entry BLOCK |
| capability binding | `capability_binding_guard.py` | runtime/governance manifest | unresolved ID |
| drift | `drift_guard.py` | new core module | no import BLOCK; similarity/radius WARN |
| reuse declaration | `reuse_gate.py` | new core module | missing reuse check BLOCK |
| import boundary | `check_import_boundaries.py` | code | cross-layer import BLOCK |
| migration lock | `migration_status.py --check` | migration | unregistered BLOCK |
| PR template | `pr-template.yml` | PR opened/edited | missing section BLOCK |
| human approval | `governance-gate.yml` | PR | missing label BLOCK |

## 4. Change size

```text
effective lines = added + modified
exclude blank lines and single-line comments
deleted lines do not count
```

```text
>= 300  WARN
>= 500  BLOCK
```

Over 500 requires:

```text
[BULK_CHANGE_APPROVED]
docs/bulk-change-<topic>.md
human review
```

Forbidden:

```text
splitting one logical change to evade 500
splitting interfaces/tests to reduce line count
```

## 5. Schema / migration

```text
new schema requires explicit GRANT
migration requires number, rollback, lock
legacy tables require schema-qualified access
destructive changes require backup
```

Checks:

```bash
python scripts/migration_status.py --check
python scripts/schema_migration_guard.py
python scripts/sql_guard.py --changed
```

## 6. Contracts / capability

```text
each capability needs contract, code entrypoint, ID
active capabilities must not duplicate exact contracts
runtime manifest and docs/capabilities must resolve
```

Checks:

```bash
python scripts/capability_guard.py
python scripts/contract_duplicate_guard.py
python scripts/capability_binding_guard.py
```

## 7. Drift gates

### G1 new core module without imports

```text
services/ routes/ code_rag/ plugins/*
new .py with no inbound import -> BLOCK
```

Excluded: `tests/ scripts/ __init__.py`.

### G2 similar function names

```text
normalized similarity >= 0.80 -> WARN
```

### G3 module radius

```text
diff spans >= 2 module directories -> WARN
```

### Reuse declaration

New core modules must write in PR body:

```text
## Reuse check
Searched: ...
Why not reuse: ...
```

## 8. Agent / Harness rules

```text
arbitration must not import Agents
Agents must not write arbitration tables
Harness must not write claims/publication/arbitration
AgentResult must pass schema
Feedback must pass bounds / human_required
```

Tests:

```text
test_agent_contracts
test_agent_intake
test_agent_registry
test_agent_feedback
test_agent_vertical
test_arbitration_contracts
test_harness_core
test_harness_mcp
```

## 9. Human approval

Explicit human approval is required for:

```text
contract/schema changes
destructive operations
merge
```

AI must not:

```text
self-merge
self-label governance-approved
skip the 500-line gate
delete legacy tables
```

## 10. CI timeouts

```text
tests  20m
sdd    10m
arch   10m
```

Required checks:

```text
tests
validate
sdd-pipeline-falsify
gate
check
contract
```

## 11. Conclusion

```text
gates are after-the-fact signals
the strongest lever is "search before writing"
```

Read the failure reason before looking for a bypass.
