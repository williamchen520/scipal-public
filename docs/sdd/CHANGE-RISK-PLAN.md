# Change Risk Plan

> Purpose: turn unknown unknowns into explicit, reviewable risk surfaces.
> This is a tracking table, not a claim that unknown unknowns can be eliminated.

## Status legend

```text
TODO       not started
DOING      implemented, not yet validated
ADVISORY   reports risk but does not block
BLOCKING   can block a merge
DONE       validated and documented
```

## Plan table

| ID | Phase | Deliverable | Acceptance | Gate mode | Status |
|---|---|---|---|---|---|
| R0 | Plan | This table | IDs, owner, acceptance, status are explicit | none | DONE |
| R1 | Risk declaration | `docs/sdd/CHANGE-RISK-TEMPLATE.json` | every Tier 2 change can declare domains, operations, blast radius, unknowns, confirmations | advisory | ADVISORY |
| R2 | Diff scanner | `scripts/risk_scan.py` | classifies destructive/schema/auth/tenant/vector/orchestration/secrets from diff and paths | advisory | ADVISORY |
| R3 | PR integration | PR template + CI report | high-risk diff produces a visible report; no block for one week | advisory | TODO |
| R4 | Blocking gate | governance integration | missing declaration or missing specific confirmation blocks Tier 2 | blocking | TODO |
| R5 | Incident memory | `docs/incidents/` template + rule link | every incident produces a new check/rule | process | TODO |
| R6 | Blind-spot review | external 1-hour review | reviewer identifies at least one missing domain; result recorded | process | TODO |
| R7 | Periodic audit | monthly checklist run | checklist reviewed; stale items updated | process | TODO |

## Tiering

```text
Tier 0  docs / UI                         -> normal checks
Tier 1  ordinary code                     -> human review + tests
Tier 2  data / schema / auth / tenant /
        vector rebuild / destructive ops  -> risk contract + specific confirmation
```

## R1/R2 scope (this iteration)

```text
- risk/change.json template
- scripts/risk_scan.py
- tests/test_risk_scan.py
- non-blocking output only
- no change to governance gate behavior
```

## R4 promotion criteria

A finding becomes blocking only after:

```text
1. one week of advisory runs
2. false-positive list reviewed
3. specific confirmation text agreed
4. exception path documented
```

## Incident-to-rule loop

```text
incident
  -> docs/incidents/YYYY-MM-DD-slug.md
  -> one new check or one new checklist item
  -> link the check in this table
```

## Non-goals

```text
do not pretend the scanner knows every unknown
do not use generic "批准" as destructive confirmation
do not replace human review with AI self-report
```
