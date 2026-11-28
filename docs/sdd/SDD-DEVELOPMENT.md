# SciPal SDD Development Guide

> Status: operational guide, 2026-11-24 (rules through Rule 13).
> Audience: the human owner and any AI agent working in `D:\sciPal`.
> This document describes how a change is proposed, implemented, checked,
> reviewed, and merged. It does not replace `.dsh_rules`; it explains the
> machine implementation of those rules.

## 1. Purpose

SciPal uses **Spec-Driven Development (SDD)** with a human approval loop:

```text
intent
  -> executable spec
  -> architecture / boundaries
  -> implementation
  -> generated evidence
  -> deterministic checks
  -> human approval
  -> merge
```

The goal is not "more process". The goal is to make these visible:

```text
what was approved
what changed
which boundary was crossed
which checks ran
what could not be verified
```

## 2. Source-of-truth order

When documents conflict, use this order:

```text
1. .dsh_rules                         collaboration and safety rules
2. ARCHITECTURE.json                  architecture constitution
3. contract/spec.json                 human-approved executable contract
   contract/approval.json             spec hash + approval
   contract/exceptions.json           explicit, expiring exceptions
4. docs/architecture/module-map.md   module boundaries and ownership
5. generated artifacts               evidence, never hand-edited
6. ADR / Runbook / plans             decisions and operations
```

Generated artifacts are **evidence**, not sources:

```text
docs/architecture/generated/routes.{md,json}
docs/architecture/generated/code-map.{md,json}
docs/architecture/generated/import-map.{md,json}
docs/architecture/generated/route-flow.{md,json}
docs/architecture/generated/binding-map.{md,json}
spec_exec/*.json
```

## 3. Rule map

The numbers below refer to `.dsh_rules`.

| Rule | Meaning |
|---|---|
| 0 | `ARCHITECTURE.json` is read-only unless a human approves a specific modification |
| 0A | Schema / interface / permission / retrieval-semantics changes need an authorization review first |
| 1 | One PR, one topic |
| 2 | Merge requires an explicit human "批准合并" |
| 3 | Research decisions and engineering implementation are separate |
| 4 | Two consecutive negative results trigger a stop-loss |
| 5 | Every round reports: what was done, evidence, what the human must decide |
| 6 | Automatic execution loop: proposal -> approval -> implementation -> tests -> worklog -> PR |
| 7 | Worklog and PR report requirements |
| 8 | PR state: Pending Review until human approval |
| 9 | No code work while the cloud model is down and the system is on local fallback |
| 10 | Single-machine development test standard |
| 11 | Physical-moat merge order: human approval + label + synchronize + green gate |
| 12 | No merge while any check is red or pending |
| 13 | Conditional merge approval: head SHA + `merge-approved` label + all green |

Rule 12 is deliberately strict:

```text
all check_runs completed
all conclusions success / neutral / skipped
failure / cancelled / timed_out / action_required / queued / in_progress
  -> do not merge
```

## 4. Required artifacts

| Artifact | Purpose | Source | Generated? |
|---|---|---|---|
| `.dsh_rules` | human + AI collaboration contract | human | no |
| `ARCHITECTURE.json` | layers, API groups, runtime, storage | human approval | no |
| `contract/spec.json` | executable rules | human approval | no |
| `contract/approval.json` | binds approval to spec hash | human | no |
| `contract/exceptions.json` | exact, expiring exceptions | human | no |
| `docs/architecture/module-map.md` | allowed/forbidden imports | human | no |
| `docs/architecture/generated/routes.md` | actual Flask route manifest | `export_routes.py` | yes |
| `docs/architecture/generated/code-map.md` | layer/API/pipeline global view | `export_code_map.py` | yes |
| `docs/architecture/generated/import-map.md` | module-level import graph | `export_code_graph.py` | yes |
| `docs/architecture/generated/route-flow.md` | route -> service -> table candidates | `export_code_graph.py` | yes |
| `docs/sdd/ACCEPTANCE-MATRIX.md` | spec rule -> acceptance -> test/CI | human | no |
| `docs/sdd/CHANGE-RISK-PLAN.md` | risk-surface rollout plan | human | no |
| `docs/sdd/GOVERNANCE-EXCEPTIONS.md` | process exceptions that cannot be repaired | human | no |
| `docs/adr/` | why major decisions were made | human | no |
| `docs/RUNBOOK.md` | start/stop/deploy/rollback/triage | human | no |
| `docs/architecture/Performance-Baseline.md` | frozen P95 profiles | human + measurement | no |
| `docs/architecture/Alerting.md` | webhook and alert rules | human | no |
| `docs/incidents/` | incident -> new rule loop | human | future |

## 5. Standard change workflow

### Phase 0 — preflight

```text
read .dsh_rules
read ARCHITECTURE.json and module-map.md
read the relevant generated maps
check git status and branch
state the one topic
```

### Phase 1 — classify risk

Use `risk_scan.py` as an advisory first pass:

```bash
python scripts/risk_scan.py --staged
```

Risk domains:

```text
database / destructive SQL
schema / migration
auth / tenant / workspace
retrieval / embedding / vector rebuild
orchestration / MCP / cron / retry
secrets
```

A Tier 2 change must include `risk/change.json`:

```json
{
  "change": "what changes",
  "domains": ["database"],
  "operations": ["drop_database"],
  "blast_radius": "production-data",
  "reversible": false,
  "backup_verified": true,
  "unknowns": ["what I am not sure about"],
  "not_checked": ["what I did not verify"],
  "required_confirmations": ["confirm deleting scipal_bench"]
}
```

`risk_scan.py` is currently **advisory**. It becomes blocking only after the
promotion criteria in `CHANGE-RISK-PLAN.md` are met.

### Phase 2 — contract and architecture

If the change touches a contract rule:

```bash
python scripts/spec_compile.py --write
python scripts/spec_check.py --check
```

If it touches `ARCHITECTURE.json`:

```text
show the proposed JSON change
explain affected routes/contracts
wait for human "批准修改"
only then edit
```

### Phase 3 — implement

```text
keep the change scoped to one topic
do not bypass route registration
do not add SQLite as a runtime path
do not put secrets in source
```

### Phase 4 — regenerate evidence

```bash
python scripts/validate_arch.py
python scripts/export_routes.py --write
python scripts/export_code_map.py --write
python scripts/export_code_graph.py --write
python scripts/check_import_boundaries.py --strict
python scripts/check_spec_trace.py
```

Check mode before commit:

```bash
python scripts/export_routes.py --check
python scripts/export_code_map.py --check
python scripts/export_code_graph.py --check
```

### Phase 5 — tests

```bash
python -m unittest discover -s tests -p "test_*.py"
```

Affected unit tests and smoke tests are mandatory even if the full suite is
slow. Record the actual count, not a historical number.

### Phase 6 — PR

PR body must include:

```text
## 0. 协作规则自检
## 1. 背景描述
## 2. 核心改动
## 3. 基准测试指标变化
```

Include:

```text
domains
blast radius
reversible?
unknowns
not checked
required confirmations
check list observed
```

### Phase 7 — CI and merge

Before merge:

```text
1. enumerate all check_runs for the head SHA
2. confirm every conclusion is success / neutral / skipped
3. if physical moat: label + synchronize + green gate (Rule 11)
4. wait for human "批准合并" (Rule 2)
5. only then merge
```

## 6. Machine enforcement matrix

| Mechanism | What it enforces | CI / hook |
|---|---|---|
| `spec_compile.py` | deterministic contract artifacts | `executable-contract.yml` |
| `spec_check.py` | approval hash + freshness | local / contract workflow |
| `validate_arch.py` | `ARCHITECTURE.json` matches Flask routes | `arch-guard`, `executable-contract` |
| `export_routes.py --check` | route manifest is current | `arch-guard` |
| `export_code_map.py --check` | global map is current | `arch-guard` |
| `export_code_graph.py --check` | import/route graphs are current | `arch-guard` |
| `check_import_boundaries.py --strict` | no forbidden imports | `arch-guard`, `pr.yml` |
| `check_spec_trace.py` | every spec rule has acceptance + test | `arch-guard`, pre-commit |
| `guard.py` | route uniqueness / coupling / TODO deadline | pre-commit, PR workflows |
| `sql_guard.py` | destructive SQL needs explicit authorization | pre-commit, `pr.yml` |
| `governance_ci.py` | physical moat + label | `governance-gate.yml` |
| `pr-template.yml` | required PR sections | PR checks |
| `risk_scan.py` | advisory risk classification | local / future R3 |
| `perf_gate.py` | health P95 gate | `perf-gate.yml` |
| `alert_health.py` | queue/backup/disk/P95 alerts | systemd timer |
| `tests/test_alerting.py` | webhook behavior | unit tests |

## 7. Synchronization matrix

| Change | Required regeneration / check |
|---|---|
| `ARCHITECTURE.json` | `validate_arch.py`; `export_code_map.py --write`; `export_code_graph.py --write`; routes if needed |
| route/blueprint | `export_routes.py --write`; `validate_arch.py`; code map if API group changes |
| `contract/spec.json` | `spec_compile.py --write`; new approval hash; `check_spec_trace.py` |
| service / module imports | `export_code_graph.py --write`; `check_import_boundaries.py --strict` |
| plugin/config/decorator binding | `export_code_graph.py --write`; `binding-map` review |
| new test / spec rule | `docs/sdd/ACCEPTANCE-MATRIX.md`; `check_spec_trace.py` |
| `module-map.md` | import-boundary check |
| ADR / Runbook | no generated artifact; update links |
| P95 baseline | `perf_gate.py`; `Performance-Baseline.md` |
| alert rules | `alert_health.py`; `Alerting.md`; timer docs |

## 8. Human approval gates

### Architecture modification

```text
human must say: 批准修改
```

### High-risk operation

```text
human must say: 批准执行
and confirm the specific operation + target
```

Examples:

```text
确认删除 scipal_bench
确认执行不可回滚 migration
确认重建全部向量索引
```

### Merge

```text
human must say: 批准合并
```

For conditional merge (all green later), Rule 13 applies:

```text
human says: 批准合并；条件：head SHA <sha>，全绿
human adds: merge-approved
waiter: scripts/merge_when_green.py
```

See [MERGE-GATE.md](MERGE-GATE.md). The label is the approval; AI must not add it.

No AI may self-approve, self-label, or merge while a check is red.

## 9. Adding a new rule or check

```text
1. state the failure mode it prevents
2. add the smallest deterministic check
3. add a positive and a negative test
4. add it to CI or pre-commit
5. link it in this table
6. add an entry to the change-risk plan if it is advisory first
```

Do not add a check that only reproduces an existing unit test.

## 10. Incidents and exceptions

An incident is not "be more careful next time". Record:

```text
docs/incidents/YYYY-MM-DD-slug.md
1. what happened
2. which unknown unknown it exposed
3. which rule/check was added
4. which test or gate prevents recurrence
```

A process exception that cannot be repaired (for example, a red check after a
merged PR) goes to `docs/sdd/GOVERNANCE-EXCEPTIONS.md`. Do not fake a green
check.

## 11. Known boundaries

```text
import-map / route-flow are static, not runtime call graphs
route-flow tables are SQL literals intersected with schema table names
risk_scan is advisory, not a proof of completeness
health P95 is gated; retrieval P95 is diagnostic (~29s locally)
webhook currently covers 5xx and 401/403; queue/backup/disk are cron checks
systemd timer files exist but are not enabled by the repository
```

Unknown unknowns cannot be eliminated by any scanner. The remaining controls
are:

```text
external blind-spot review
incident-to-rule loop
specific human confirmation
periodic checklist review
```



## 12. External dependency upgrades (DSH)

DSH is an external orchestrator, not a SciPal library. It has no LTS channel in
the tested setup, so upgrades are gated separately from code merges.

```text
tested baseline: DSH 24.21.0
contract:        packages/dsh-scipal/bridge-contract.json
smoke:           scripts/dsh_bridge_smoke.py
runbook:         docs/ops/DSH-version-lock.md
```

Rules:

```text
1. Do not auto-upgrade DSH during a research session.
2. Record the current DSH version and snapshot profile / cordis.patch.yml.
3. Start Docker and confirm deploy-app-1 is healthy.
4. Run python scripts/dsh_bridge_smoke.py; all 10 servers must PASS.
5. Confirm the scipal-* servers and tools are visible in DSH.
6. Only then update tested_dsh_version in bridge-contract.json.
7. If smoke fails, restore the previous installer/profile; do not lower checks.
```

The bridge smoke validates MCP server/tools, not DSH's internal bundle schema.
That is why the contract is external and the SciPal API/worker/DB stay usable
even when DSH is rolled back.

## 13. Pre-merge checklist

```text
[ ] one topic
[ ] .dsh_rules read
[ ] architecture / contract approval if needed
[ ] generated maps checked
[ ] import boundaries strict
[ ] spec traceability
[ ] affected + full tests
[ ] if upgrading DSH: bridge smoke PASS + version recorded
[ ] PR body sections and risk declaration
[ ] physical-moat label if needed
[ ] all check_runs success / neutral / skipped
[ ] human "批准合并"
```
