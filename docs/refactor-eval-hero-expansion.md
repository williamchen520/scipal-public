# Refactor: P1-5 — expand eval/hero golden cases

[OVERWRITE_ALLOW]

## Why

`eval/hero` contained only two cases, which were too narrow to support
capability-quality claims across the code workbench.

## Implementation

Expanded `eval/hero` from 2 to 10 deterministic cases:

```text
existing code workbench proposal case
existing hidden parameter case
hidden scientific constants
argparse CLI parameter separation
Nextflow params
R optparse
shell defaults
YAML QC config
Snakemake config with unresolved required reference
Nextflow model/reference parameters
```

Added:

```text
eval/hero/README.md
tests/test_eval_hero_suite.py
  enforces at least 10 unique cases
  runs every proposal or parameter case
```

## Verification

```text
eval hero suite + existing hero tests: 5 tests, OK
```
