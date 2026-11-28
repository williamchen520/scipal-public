# Hypothesis Versioning

## Model

```text
hypotheses.current_version  -> pointer only
hypothesis_versions         -> append-only history
hypothesis_claims.based_on_version
hypothesis_candidates.based_on_version
hypothesis_assessments.based_on_version
```

A version is identified by:

```text
(hypothesis_id, version)
```

`content_hash`:

```text
sha256(statement + "\n" + rationale)
```

## Rules

```text
1. Versions are append-only; never update statement/rationale in place.
2. current_version only points at the latest version.
3. New claims/candidates record the version they were evaluated against.
4. Assessments are bound to based_on_version.
5. Historical rows with NULL based_on_version are unknown, not backfilled.
6. A changed statement requires a new version; do not silently overwrite.
```

## Why candidates and claims are bound

A candidate collected against version 1 may be irrelevant after the hypothesis
statement changes in version 2. Without `based_on_version`, the UI cannot tell:

```text
this candidate supports the old statement
vs
this candidate supports the current statement
```

The same applies to claims attached to a hypothesis.

## Current limitation

Existing rows created before migration 068 have:

```text
based_on_version = NULL
```

That means "unknown provenance", not "version 1". Do not fake a backfill.

## API/CLI behavior

```text
hypothesis.py version --id ... --statement ...
  -> creates version N+1
  -> updates current_version

hypothesis.py collect ...
  -> records based_on_version = current version

hypothesis.py attach ...
  -> records based_on_version = current version

hypothesis.py assess ...
  -> already records based_on_version
```

## Version change checklist

```text
[ ] statement/rationale changed intentionally
[ ] new version written
[ ] old candidates/claims still visible with their version
[ ] new collect uses new version
[ ] assessment references the intended version
```
