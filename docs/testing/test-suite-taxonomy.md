# Test Suite Taxonomy — T1

## Canonical suites

| Suite | Run mode | Resources | Meaning |
|---|---|---|---|
| `unit-default` | default | CPU | Default local regression suite |
| `env-pg` | explicit | PostgreSQL | Database, migration, proposal/test DB tests |
| `env-runtime` | explicit | runtime assets | Docling, local PDF/JATS fixtures, model/runtime-dependent tests |
| `env-os` | explicit | OS capability | Symlink or filesystem privilege tests |
| `e2e` | explicit | Docker/browser | Nextflow, Docker and browser end-to-end tests |
| `perf-eval` | explicit | long CPU / optional GPU | Performance and evaluation tests |

## Metadata

Manifest:

```text
tests/test_suites.json
```

Generated/checked by:

```text
python scripts/check_test_suites.py --check
python scripts/check_test_suites.py --write
```

The manifest stores the definitions of the six suites and one entry for every
`env_gated` test. The default discovery rule assigns every other discovered
test to `unit-default`.

## Current classification

```text
default tests              2892
env_gated decorated          64
env_gated hidden             62
env-gated family counts
  env-pg                     59
  env-runtime                 3
  e2e                          1
  env-os                       1
```

Two `env_gated` entries are currently active in the default suite because their
local fixture conditions pass:

```text
test_journal_optimizer.JournalOptimizerTests.test_real_pdf_title_extraction
test_source_records.SourceRecordTests.test_pmc_adapter
```

## Failure behavior

The check fails when:

```text
manifest is missing or has an unknown schema
the default suite or suite set changes
an env_gated test is missing from the manifest
a manifest entry no longer exists in source
an env_gated test family changes without updating the manifest
```

Every default-discovered test is explicitly assigned by the default rule;
there is no silent “unknown” suite.
