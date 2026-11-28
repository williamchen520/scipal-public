# PRE-002 Change Size Gate

PRE-002 runs with PRE-006 at pre-commit and in `arch-guard`.

## Counting

```text
effective lines = added + modified lines from the diff
- blank lines excluded
- single-line comments excluded (#, //, --, /*, <!--)
- deleted lines excluded
- modified lines appear as additions in the diff
```

The script is the sole authority; no model-side estimation.

## Thresholds

```text
>= 300  YELLOW  report and warn; commit continues
>= 500  RED     block; DSH cannot commit/merge without approval
```

Per-file high risk:

```text
stock module + test contract + >= 200 effective lines in that file
=> HIGH warning in the report, independent of total size
```

## Blocked at RED

```text
1. stage docs/bulk-change-<topic>.md containing [BULK_CHANGE_APPROVED]
2. human reviews contract / stock changes / tests and approves
3. SCIPAL_BULK_CHANGE_APPROVED=1 git commit ... [BULK_CHANGE_APPROVED]
```

CI allows RED only when the PR has the `BULK_CHANGE_APPROVED` label (human
review). A one-commit sentinel makes commit-msg require the tag.

## Anti-splitting

PRE-002 checks one commit. Splitting one coherent requirement, interface change,
or its tests across commits to stay below 500 is forbidden by the DSH behavior
rule, not by the script.
