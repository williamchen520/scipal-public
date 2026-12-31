# PRE-002 Change Risk Gate (v2)

> Date: 2026-12-28
> Status: v2 P1-P5 implemented; legacy v1 CLI retired after V33.97 release
> Plan: [PRE-002 v2 risk gate plan](../plans/2026-12-28-pre002-risk-gate-v2-plan.md)

PRE-002 runs with PRE-006 at pre-commit, PR arch-guard and
`local_merge_gate`. PRE-006 stock-module overwrite protection remains a
separate gate.

## Size report, not a standalone block

```text
effective lines = added + modified code lines
- blank lines excluded
- single-line comments excluded
- deleted lines excluded
```

The report records total/source/test effective lines, changed modules and
test files. Size levels are informational:

```text
>= 300   SIZE_WARN
>= 1000  SIZE_LARGE
no line-count-only BLOCK
```

### Fixture / vendor snapshots

Pinned fixture snapshots and vendored source trees are real repository bytes
but are not day-to-day review cost. They are reported in a separate bucket:

```text
fixture_effective        effective lines in fixture/vendor snapshots
fixture_source_effective fixture lines outside test paths
fixture_test_effective   fixture lines under test paths
fixture_files_changed    those paths
raw_effective            normal review lines + fixture lines
```

`total_effective`, `source_effective`, `test_effective` and `size_level`
cover normal review code only. The historical v1 comparison
`legacy_v1.level` still uses `raw_effective` so old/new reports can be
compared (read-only audit field; the v1 CLI is retired). Risk classes,
test-integrity checks and human approval are unchanged (report layer only).

## Risk classes

High-risk changes require human review. Initial deterministic path classes:

```text
GATE_SELF           precheck / hooks / CI / local merge gate
AUTH_SECURITY       auth, tenancy, governance, user, secret boundaries
DATA_SCHEMA         migrations, schema guards, migration lock
PUBLIC_CONTRACT     routes, API/MCP, contracts, architecture/spec
EXECUTION_BOUNDARY  sandbox, process, attestation, harness execution
DEPLOY_DEPENDENCY   deployment, Docker, dependency manifests
```

The path list lives in `scripts/classify_changes.py`; the current report
contract is produced by `scripts/precheck_change_size.py`.

## Test integrity

The v2 report also detects test weakening:

```text
test_file_removed
test_unit_removed
assertions_removed
skip_added
```

Python skip detection uses AST semantics; string literals are not treated as
skip markers. These findings set `risk.level=REVIEW_REQUIRED` and require
human approval.

## Runtime behavior

| Context | Command | Behavior |
|---|---|---|
| pre-commit | `--staged --policy v2` | report only; no bulk sentinel or commit tag |
| PR arch-guard | `--base origin/<base> --policy v2 --enforce-risk` | unapproved risk returns 1 |
| local merge gate | same v2 report | unapproved risk returns human approval required |
| internal error | any mode | returns 2, never a silent pass |

The only supported CLI policy is v2. The legacy rollback aliases
`--legacy-size-gate` and `--policy v1` were retired after the V33.97 release
(tag `v33.97-research-preview`, 2026-12-29) and now fail with argparse exit
code 2. Hotfix rollback is a revert of the retirement commit; the v2 report
keeps the read-only `legacy_v1` audit comparison fields.

## Human approval

```text
PR label:  BULK_CHANGE_APPROVED
local env: not accepted (ignored by precheck_change_size)
```

The PR label means "high-risk change reviewed", not "more than 500 lines".
Local/automation environments cannot self-approve with an environment
variable; CI maps the human-controlled PR label to the approval source. A
local high-risk change must use the human gate path or a signed exception
credential. The agent must not self-approve, self-label or auto-merge.

Changing `local_merge_gate.py` or another protected gate file additionally
requires the existing signed gate-change exception. A risk approval cannot
replace that exception.

## Report fields

```text
policy_version = pre002-v2
size_level     = NORMAL | SIZE_WARN | SIZE_LARGE
risk_level     = NONE | REVIEW_REQUIRED
decision       = PASS | WARN | BLOCK
size           = review total/source/test + raw/fixture effective lines + modules + files
risk           = classes + matches + test_integrity + approval metadata
legacy_v1      = old raw line-count level retained for audit comparison (read-only; v1 CLI retired)
```

The target file is not part of this gate; H5 code materialization uses H5.1
hash-verified full files and H5.2 edit context.
