# Backend Completion Plan

> Date: 2026-12-21  
> Status: active  
> Scope: backend hardening, boundary checks, code workbench consistency, desktop release follow-up  
> Principle: one small PR per item; no new route without architecture approval

## Completed foundation

```text
POST /api/code/review-decisions
bundle_digest verification and plan_digest derivation
SQL statement spans and parent_span_id chains
runtime_call edges and task trace query
centralized APP_VERSION
frontend/desktop portable POC
```

## Work plan

| ID | Work item | Output | Acceptance | Priority | Status |
|---|---|---|---|---|---|
| B1 | Boundary and credential guards in local CI | local CI runs boundary-map and DSH secret-exposure checks | local_ci passes and blocks regressions | P0 | DONE |
| B2 | Backend plan status reconciliation | refresh stale status tables in `docs/plans/` with code evidence | open items match actual tests/code | P0 | DONE |
| B3 | Code workbench read/audit consistency | read model or query surface for review decisions and audit events | decision, bundle, plan, event can be traced together | P1 | DONE |
| B4 | Remaining credential/isolation checks | documented and automated deployment-level checks | no unreviewed credential exposure in bundle/config | P1 | DONE |
| B5 | Desktop release engineering | signed installer schedule, update policy | release checklist executable | P2 | IN PROGRESS (unsigned installer built; certificate pending) |

## B1 evidence

```text
scripts/local_ci.py
  check_boundaries.py --strict
  check_dsh_secret_exposure.py
boundary-map: 0 errors, 0 warnings
DSH secret exposure guard: OK
```

## B2 evidence

```text
docs/plans/small-team/00-dsh-scipal-platform-plan.md
  S0-S7 marked DONE with implementation/test references
docs/plans/codegraph/00-binding-runtime-plan.md
  P1-P3 marked implemented
```

## B3 evidence

```text
GET /api/audit?aggregate_type=code_review&action=code.review.decided
PaperStore audit query/page/export/stats accept aggregate_type
decision metadata includes bundle_digest / plan_digest
```

## B4 evidence

```text
scripts/check_dsh_deployment_isolation.py
  rejects inherited DSNs and human-action token
  checks SCIPAL_API_ENV_FILE for forbidden keys
tests.test_dsh_deployment_isolation: 3 tests, OK
docs/ops/DSH-Credential-Isolation.md documents the deployment doctor
```

## B5 evidence

```text
scripts/check_desktop_release.py
  verifies zip checksum + exe presence
  reports Authenticode signature status
  --require-signature gate
tests.test_desktop_release_check: 3 tests, OK
```

Update-policy evidence:

```text
docs/ops/desktop-update-policy.md
  stable channel, manual-verified-portable policy
  required release-manifest fields
  no silent executable download
scripts/check_desktop_release.py --output release.json
```

Installer guard evidence:

```text
scripts/install_desktop.ps1
  verifies zip .sha256 by default
  -RequireSignature verifies extracted exe before shortcuts
  -SkipChecksum is explicit local-development opt-out
```

Signing/installer evidence:

```text
docs/ops/desktop-signing-schedule.md
deploy/desktop/scipalremote.iss
scripts/build_desktop_installer.ps1
  -DryRun prints iscc command
  -RequireSignature blocks unsigned source exe
current artifact: dist-desktop/SciPalRemote.zip, NotSigned
Inno Setup 6 is installed in the user profile
unsigned installer EXE is built locally
```

Unsigned installer evidence:

```text
scripts/build_desktop_installer.ps1
  builds SciPalRemoteSetup.exe and .sha256
  -RequireSignature checks source exe and final installer
dist-desktop/SciPalRemoteSetup.exe
  local-only unsigned installer
  silent install exit 0
  installed SciPalRemote.exe --version: SciPalRemote 0.1.0
```

Update-manifest gate:

```text
scripts/check_desktop_update.py
  - channel / newer-version / signed-target gates
tests.test_desktop_update_check: 3 tests, OK
```
