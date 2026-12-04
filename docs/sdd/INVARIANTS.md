# HITL Invariants — C-03 status

Source: `contract/hitl.spec.json` (normative).
Checker: `scripts/check_invariants.py`.

| ID | Statement (short) | Check | Status |
|---|---|---|---|
| I1 | H1→H5 order cannot skip; every transition emits an event | manual | not implemented |
| I2 | Arbitration does not import claims/review/agents | static import scan | pass |
| I3 | Agents do not write arbitration.cases/events | static SQL scan | pass |
| I4 | working→formal requires scope gate | SQL audit event | implemented |
| I5 | Formal requires evidence + snapshot; stale anchor blocked | SQL evidence/snapshot | partial (anchor column absent) |
| I6 | Unresolved H5 blocks formal accept | SQL disputed case | implemented |
| I7 | Execution failure goes retry/waiting_human, never fake success | SQL agent_tasks | implemented |
| I8 | HITL states transition only through human action | SQL actor | implemented |
| I9 | DSH orchestrates but does not adjudicate | static SQL scan | pass |
| I10 | Every state transition writes an audit event | SQL audit join | implemented |
| I11 | Harness does not write claims/publication/arbitration | static SQL scan | skipped if no harness dir |

## Run

```text
python scripts/check_invariants.py
python scripts/check_invariants.py --dsn "$SCIPAL_CORE_DSN" --json
```

Without a DSN, SQL checks report `manual`; they never report `pass` without
executing. This is deliberate.

## Known gaps

- I1 needs a reliable H1–H5 event sequence source; none exists today.
- I5 cannot check anchor freshness because the schema has no anchor column.
- I10 matches `audit_events.aggregate_id` and timestamp; it is conservative.
