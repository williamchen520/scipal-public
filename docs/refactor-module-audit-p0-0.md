# Refactor: module-audit P0-0 — remove BOM blind spots

[OVERWRITE_ALLOW]
[BULK_CHANGE_APPROVED]

## Why

The module audit found 11 BOM-affected production modules that were invisible to
AST-based code graph and boundary checks. A repository-wide scan found 41 BOMs,
including tests, scripts, eval, and `contract_app.py`.

This is P0-0 of the approved
`docs/plans/2026-12-24-module-audit-remediation-plan.md`.

## Impact

```text
removed UTF-8 BOM from all Python files
scripts/export_code_graph.py --check now fails when parse_errors > 0
rebuilt docs/architecture/generated/*
recalibrated docs/architecture/baselines.json:
  parse_errors: 0
  modules: 673
  cycles: 7
  internal_imports: 1355
  production_lines: 116803
```

Baseline increases are reviewed: they expose dependencies from modules that
were previously hidden by BOM parse failures. `cycles=7` is real current debt.

## Verification

```text
export_code_graph.py --check: up to date
parse_errors: 0
check_baselines.py: regressions=[]
```
