# Rule Ledger (S-01)

Last updated: 2026-12-03.

`rule-ledger.json` records every top-level rule in `.dsh_rules` with:

| Field | Meaning |
|---|---|
| `rule_id` | stable identifier |
| `origin` | source document |
| `scope` | what changes it governs |
| `last_saved` | last date the rule actually blocked or caught something; `null` = not backfilled |
| `never_retire` | core safety rules that cannot be retired |

## Quarterly review

Once per quarter:

1. List rules whose `last_saved` is older than 6 months or still `null`.
2. For each candidate, record one of:
   - keep: explain the expected future trigger;
   - merge into another rule;
   - retire: require explicit human approval.
3. `never_retire: true` rules are never candidates.
4. Update this ledger and `.dsh_rules` in the same PR.

## Why `null`

We do not invent historical save dates. `null` means the backfill is pending and
the rule must be reviewed, not that the rule is useless.

## Boundary

This is a human-reviewed ledger, not a runtime gate. It does not add a new CI
check; the existing gates remain unchanged.
