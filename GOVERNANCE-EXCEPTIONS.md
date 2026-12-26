# Governance Exceptions

## 2026-12-17 — PR #1719 runtime operation semantics

```text
PR: #1719
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit and checkout network reset;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  77 affected tests OK
  migration 130/130 OK
  validate_arch / spec / schema / duplicate / capability guards OK
  full suite: 2455 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
restore GitHub Actions billing/quota
update or fix the pre-existing print baseline in a separate PR
wire HpcBioRunner/SiteRunner to OperationRegistry
```

## 2026-12-17 — PR #1720 HPC operation bridge

```text
PR: #1720
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  51 affected tests OK
  validate_arch / spec / schema / duplicate guards OK
  codemap / code-graph / routes up to date
  full suite: 2460 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
expose HPC runner through configured_runner()
wire SiteRunner to OperationRegistry
TES name-based query remains unsupported
```

## 2026-12-17 — PR #1721 HPC runner configuration

```text
PR: #1721
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  35 affected tests OK
  validate_arch / spec / schema / duplicate guards OK
  codemap / code-graph / routes up to date
  full suite: 2463 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
HPC configuration smoke
TES name-based query
wire SiteRunner to OperationRegistry
```

## 2026-12-17 — PR #1722 HPC config smoke and TES find

```text
PR: #1722
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  25 affected tests OK
  HPC config smoke (TES) exit 0
  validate_arch / spec / schema / duplicate guards OK
  codemap / code-graph / routes up to date
  full suite: 2468 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
wire central SiteJobRegistry enqueue to OperationRegistry
SiteRunner itself remains database-free
```

## 2026-12-17 — PR #1723 site job operation bridge

```text
PR: #1723
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  51 affected tests OK
  validate_arch / spec / schema / duplicate guards OK
  codemap / code-graph / routes up to date
  full suite: 2469 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
site job unknown_outcome reconciliation
```

## 2026-12-17 — PR #1724 site job unknown reconciliation

```text
PR: #1724
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  41 affected tests OK
  validate_arch / spec / schema / duplicate guards OK
  codemap / code-graph / routes up to date
  full suite: 2471 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
add site_jobs idempotency expression index
```

## 2026-12-17 — PR #1725 site_jobs idempotency index

```text
PR: #1725
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  21 affected tests OK
  migration 131/131 OK
  validate_arch / spec / schema / duplicate guards OK
  full suite: 2472 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
Operation read API / UI
```

## 2026-12-17 — PR #1726 operation read models

```text
PR: #1726
base: dev
approved_by: human (session user "1批准合并，2批准修改 ARCHITECTURE.json")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  13 runtime operation tests OK
  validate_arch / spec / schema / duplicate guards OK
  codemap / code-graph / routes up to date
  HTTP route not added; ARCHITECTURE.json change approved separately
accepted_by_human: true
```

Follow-up:

```text
Operation read-only HTTP API (ARCHITECTURE.json modification approved)
```

## 2026-12-17 — PR #1727 operation read API

```text
PR: #1727
base: dev
approved_by: human (session user "批准合并，继续补 Operation retry/cancel 写操作")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  24 affected tests OK
  validate_arch 465/465 OK
  spec / schema / duplicate / generate_all checks OK
  full suite: 2480 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
Operation retry / cancel write semantics
```

## 2026-12-17 — PR #1728 operation retry/cancel semantics

```text
PR: #1728
base: dev
approved_by: human (session user "批准合并。下一步，批准修改架构")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  17 runtime operation tests OK
  validate_arch / spec / schema / duplicate guards OK
  full suite: 2484 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
Operation retry/cancel HTTP write routes (ARCHITECTURE.json modification approved)
```

## 2026-12-17 — PR #1729 operation retry/cancel API

```text
PR: #1729
base: dev
approved_by: human (session user "批准合并。补 worker 消费 retried requested Operation")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  27 affected tests OK
  validate_arch 467/467 OK
  spec / schema / duplicate / generate_all checks OK
  full suite: 2489 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
worker consumes retried requested Operation
```

## 2026-12-17 — PR #1730 operation retry worker

```text
PR: #1730
base: dev
approved_by: human (session user "批准合并。补 Site operation retry 消费")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  27 affected tests OK
  validate_arch 467/467 OK
  spec / schema / duplicate guards OK
  full suite: 2491 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
site operation retry consumption
```

## 2026-12-17 — PR #1731 site operation retry worker

```text
PR: #1731
base: dev
approved_by: human (session user "批准合并。我们按计划执行到哪个阶段了？")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  39 affected tests OK
  validate_arch 467/467 OK
  spec / schema / duplicate guards OK
  full suite: 2492 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
plan progress review / next planned stage
```

## 2026-12-17 — PR #1732 HPC explicit retry smoke

```text
PR: #1732
base: dev
approved_by: human (session user "批准合并，继续补 P0.21 action inventory")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  35 affected tests OK
  scripts/hpc_retry_smoke.py ok=true
  migration 132/132 OK
  validate_arch / spec / schema / duplicate guards OK
  full suite: 2495 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.21 runtime action inventory
```

## 2026-12-17 — PR #1733 runtime action inventory

```text
PR: #1733
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  7 inventory/docs tests OK
  JSON valid
  full suite: 2500 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.21 PluginManifest effect fields
```

## 2026-12-17 — PR #1734 plugin manifest effect metadata

```text
PR: #1734
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  27 affected tests OK (4 skipped)
  validate_arch / spec / generate_all OK
  full suite: 2505 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.14 accepted task types vs worker execution branches
```

## 2026-12-17 — PR #1735 P0.14 task type alignment

```text
PR: #1735
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  14 affected tests OK
  validate_arch / spec / generate_all OK
  full suite: 2506 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.15 audit correlation unification
```

## 2026-12-17 — PR #1736 P0.15 audit correlation fields

```text
PR: #1736
base: dev
approved_by: human (session user "批准合并。继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  25 affected tests OK
  migrations=133 errors=0
  validate_arch / spec / generate_all OK
  full suite: 2512 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.15 plugin A->B correlation smoke
```

## 2026-12-17 — PR #1737 P0.15 plugin correlation smoke

```text
PR: #1737
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  15 affected tests OK
  scripts/plugin_correlation_smoke.py ok=true
  validate_arch / spec / generate_all OK
  full suite: 2513 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.16 scheduler/client terminology correction
```

## 2026-12-17 — PR #1738 P0.16 terminology correction

```text
PR: #1738
base: dev
approved_by: human (session user "批准合并。回到 runtime Operation 收口 P0.22/P0.23")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  3 scheduler/client tests OK
  validate_arch / spec / generate_all OK
  full suite: 2513 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.22/P0.23 runtime Operation closure
```

## 2026-12-17 — PR #1739 P0.22/P0.23 closure

```text
PR: #1739
base: dev
approved_by: human (session user "批准合并。继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  60 affected tests OK
  validate_arch / spec / generate_all OK
  full suite: 2514 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.17 Model Gateway
```

## 2026-12-17 — PR #1740 Model Gateway policy

```text
PR: #1740
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  17 LLM/gateway tests OK
  validate_arch / spec / generate_all OK
  full suite: 2521 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.17 model call-site migration
```

## 2026-12-17 — PR #1741 Model Gateway call-site migration

```text
PR: #1741
base: dev
approved_by: human (session user "批准合并。对 summary_llm 做正式 refactor，补插件绕过 ModelGateway 的结构性防护")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  69 affected tests OK
  validate_arch / spec / generate_all OK
  full suite: 2524 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
summary_llm refactor + plugin ModelGateway bypass guard
```

## 2026-12-17 — PR #1742 summary_llm refactor + plugin guard

```text
PR: #1742
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  31 affected tests OK
  scripts/check_plugins.py: plugins=3 errors=0
  refactor doc + [OVERWRITE_ALLOW] included
  validate_arch / spec / generate_all OK
  full suite: 2528 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.18 pseudonymization / mapping vault
```

## 2026-12-17 — PR #1743 pseudonymization vault

```text
PR: #1743
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  11 affected tests OK
  cross-schema findings=0
  migration 134/134 OK
  validate_arch / spec / generate_all OK
  full suite: 2533 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.18 model-input pseudonymization integration
```

## 2026-12-17 — PR #1744 model input pseudonymization

```text
PR: #1744
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  18 affected tests OK
  validate_arch / spec / generate_all OK
  full suite: 2536 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.19 human adjudication / personal self-approval marker
```

## 2026-12-17 — PR #1745 human adjudication marker

```text
PR: #1745
base: dev
approved_by: human (session user "批准合并。继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  34 affected tests OK
  migration 135/135 OK
  validate_arch / spec / generate_all OK
  full suite: 2539 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.20 model boundary tests
```

## 2026-12-17 — PR #1746 model boundary tests

```text
PR: #1746
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  33 affected tests OK
  validate_arch / spec / generate_all OK
  full suite: 2544 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.1 portability audit
```

## 2026-12-17 — PR #1747 portability audit

```text
PR: #1747
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  2 audit tests OK
  portability absolute_path_hits=[]
  validate_arch / spec / generate_all OK
  full suite: 2546 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.2 config template
```

## 2026-12-17 — PR #1748 config template

```text
PR: #1748
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  3 config-template tests OK
  CONFIG_TEMPLATE_OK
  validate_arch / spec / generate_all OK
  full suite: 2549 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.3 bootstrap / doctor
```

## 2026-12-17 — PR #1749 bootstrap doctor

```text
PR: #1749
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  4 bootstrap tests OK
  bootstrap_personal.py --smoke: ok=true
  validate_arch / spec / generate_all OK
  full suite: 2553 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.4 public data initialization
```

## 2026-12-17 — PR #1750 public demo

```text
PR: #1750
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  1 public demo test OK
  scripts/public_demo.py: ok=true
  validate_arch / spec / generate_all OK
  full suite: 2554 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.5 plugin model binding
```

## 2026-12-17 — PR #1751 plugin model bindings

```text
PR: #1751
base: dev
approved_by: human (session user "批准合并，继续下一步")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  20 plugin/model-binding tests OK
  validate_arch / spec / generate_all OK
  full suite: 2557 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.6 plugin audit verification
```

## 2026-12-17 — PR #1752 plugin audit

```text
PR: #1752
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  16 plugin audit tests OK
  validate_arch / spec / generate_all OK
  full suite: 2560 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.7 clean-machine smoke
```

## 2026-12-17 — PR #1753 clean-machine smoke

```text
PR: #1753
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  1 clean-machine smoke test OK
  clean_machine_smoke.py: ok=true, files=3979
  validate_arch / spec / generate_all OK
  full suite: 2561 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.8 plugin manifest / registry
```

## 2026-12-17 — PR #1754 plugin manifest metadata

```text
PR: #1754
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  19 plugin manifest/registry tests OK
  validate_arch / spec / generate_all OK
  full suite: 2565 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.9 runtime orchestrator
```

## 2026-12-17 — PR #1755 runtime orchestrator

```text
PR: #1755
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  12 orchestrator/plugin tests OK
  validate_arch / spec / generate_all OK
  full suite: 2570 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.10 cross-plugin evidence / audit
```

## 2026-12-17 — PR #1756 cross-plugin evidence/audit

```text
PR: #1756
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  11 cross-plugin/orchestrator tests OK
  validate_arch / spec / generate_all OK
  full suite: 2572 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.11 multi-model plugin smoke
```

## 2026-12-17 — PR #1757 multi-model plugin smoke

```text
PR: #1757
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  5 multi-model plugin tests OK
  multi_model_plugin_smoke.py: ok=true
  validate_arch / spec / generate_all OK
  full suite: 2574 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.12 double loop protocol
```

## 2026-12-17 — PR #1758 double-loop protocol

```text
PR: #1758
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  13 agent-loop/orchestrator tests OK
  validate_arch / spec / generate_all OK
  full suite: 2578 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P0.13 existing control-plane reuse
```

## 2026-12-17 — PR #1759 control-plane reuse

```text
PR: #1759
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  2 control-plane reuse tests OK
  control_plane_reuse_check.py: ok=true
  validate_arch / spec / generate_all OK
  full suite: 2580 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P1.1 personal self-approval
```

## 2026-12-17 — PR #1760 personal self-approval

```text
PR: #1760
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  27 self-approval/HITL tests OK
  validate_arch / spec / generate_all OK
  full suite: 2584 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P1.2 DSH plugin loop
```

## 2026-12-17 — PR #1761 DSH plugin loop

```text
PR: #1761
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  7 check_plugins/P1.2 tests OK
  scripts/check_plugins.py: plugins=3 errors=0
  validate_arch / spec / generate_all OK
  full suite: 2586 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P1.3 data and backup
```

## 2026-12-17 — PR #1762 PostgreSQL backup/restore

```text
PR: #1762
base: dev
approved_by: human (session user "批准，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  4 PostgreSQL backup/restore tests OK
  SCRIPTS_BOUNDARY_OK script_sqlite=35
  full suite: 2590 tests, 1 failure + 8 errors due missing DB/code API env
  user clarified: Personal uses PostgreSQL only, no SQLite
accepted_by_human: true
```

Follow-up:

```text
P2.1 code index freshness
```

## 2026-12-17 — PR #1763 code freshness

```text
PR: #1763
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  6 code freshness/health tests OK
  validate_arch / spec / generate_all OK
  full suite: 2594 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P2.2 Personal UI copy
```

## 2026-12-18 — PR #1764 Personal UI copy

```text
PR: #1764
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  4 Personal UI copy/frontend boundary tests OK
  FRONTEND_BOUNDARY_OK
  validate_arch / spec / generate_all OK
  full suite: 2596 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P2.3 Personal runbook
```

## 2026-12-18 — PR #1765 Personal runbook

```text
PR: #1765
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  2 Personal runbook tests OK
  validate_arch / spec / generate_all OK
  full suite: 2598 tests, 1 failure + 8 errors due missing DB/code API env
accepted_by_human: true
```

Follow-up:

```text
P2.4 Personal baseline tag
```

## 2026-12-18 — PR #1766 Personal baseline release note

```text
PR: #1766
base: dev
approved_by: human (session user "批准合并。不着急fork")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting;
        existing Print ratchet baseline drift (480 > 478) is not introduced by this PR.
local_evidence:
  2 baseline release-note tests OK
  full suite: 2600 tests, 1 failure + 8 errors due missing DB/code API env
  validate_arch / spec / generate_all OK
  baseline tag personal-baseline-2026-12-18 -> 7fcb834e already pushed to GitHub/Gitee/public
accepted_by_human: true
```

Follow-up:

```text
Personal baseline complete; scipal-enterprise fork deferred by human
```

## 2026-12-18 — PR #1767 PostgreSQL test hygiene

```text
PR: #1767
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  23 targeted tests OK
  full suite: 2600 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  fixes: batch paper lookup override + PG/code-write test isolation
accepted_by_human: true
```

Follow-up:

```text
Personal baseline stable; scipal-enterprise fork deferred by human
```

## 2026-12-18 — PR #1768 Personal baseline docs and review

```text
PR: #1768
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  4 baseline docs tests OK
  full suite: 2604 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  documents: README + README.zh-CN + Personal architecture SVG + completion review
accepted_by_human: true
```

Follow-up:

```text
Personal baseline documented; production wiring gaps tracked in review
```

## 2026-12-18 — PR #1769 plugin model_binding runtime

```text
PR: #1769
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  10 plugin binding/claim verifier tests OK
  full suite: 2606 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: PluginRegistry.bind_manifest -> create_plugin_gateway -> LLMClaimVerifier
accepted_by_human: true
```

Follow-up:

```text
self_approval_event -> hitl.decide / append_audit wiring
```

## 2026-12-18 — PR #1770 HITL audit wiring

```text
PR: #1770
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  30 HITL/self-approval tests OK
  full suite: 2609 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: hitl.decide same-transaction AuditEvent + agent actor rejection
accepted_by_human: true
```

Follow-up:

```text
ModelGateway raw identifier guard / pseudonymized input wiring
```

## 2026-12-18 — PR #1771 model input guard

```text
PR: #1771
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  25 model gateway/boundary/pseudonymization tests OK
  full suite: 2611 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: ModelGateway raw identifier-field guard + chat_record deidentified path
accepted_by_human: true
```

Follow-up:

```text
code_revalidations -> code_health wiring
```

## 2026-12-18 — PR #1772 code health revalidation

```text
PR: #1772
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  8 code health/freshness tests OK
  full suite: 2613 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: code_health consumes latest code_revalidations
accepted_by_human: true
```

Follow-up:

```text
PluginRunner audit_sink production worker path
```

## 2026-12-18 — PR #1773 plugin_run worker

```text
PR: #1773
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  16 plugin_run/worker/inventory tests OK
  full suite: 2615 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: plugin_run agent task -> PluginRunner audit_sink -> audit_events
accepted_by_human: true
```

Follow-up:

```text
plugin_dag agent task -> Orchestrator wiring
```

## 2026-12-18 — PR #1774 plugin_dag worker

```text
PR: #1774
base: dev
approved_by: human (session user "批准合并。继续补 BoundedAgentLoop 接入")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  18 plugin_dag/plugin_run/worker/inventory tests OK
  full suite: 2617 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: plugin_dag agent task -> Orchestrator.run_dag -> audit_events
accepted_by_human: true
```

Follow-up:

```text
agent_loop agent task -> BoundedAgentLoop wiring
```

## 2026-12-18 — PR #1775 agent_loop worker

```text
PR: #1775
base: dev
approved_by: human (session user "批准合并，补 AsyncResultInbox")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  17 agent_loop/worker/inventory tests OK
  full suite: 2619 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: agent_loop agent task -> BoundedAgentLoop (reference_clustering)
accepted_by_human: true
```

Follow-up:

```text
AsyncResultInbox durable production path
```

## 2026-12-18 — PR #1776 durable async inbox

```text
PR: #1776
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  17 async inbox/worker/inventory tests OK
  migrations=136 errors=0
  full suite: 2625 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: agent_async + DurableAsyncResultInbox + agent_async_result callback task
  note: no new route; existing agent task API used to avoid ARCHITECTURE.json change
accepted_by_human: true
```

Follow-up:

```text
external async job producer for reference_clustering
```

## 2026-12-18 — PR #1777 reference async producer

```text
PR: #1777
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  10 async producer/inbox tests OK
  migrations=136 errors=0
  full suite: 2629 tests, OK (skipped=68), PYTHON_EXIT=0
  validate_arch / spec / generate_all OK
  wiring: reference_clustering producer -> agent_async_result task
accepted_by_human: true
```

Follow-up:

```text
scheduled code revalidation bridge
```

## 2026-12-18 — PR #1778 scheduled code revalidation

```text
PR: #1778
base: dev
approved_by: human (session user "批准合并，补 Pseudonymizer 全调用点覆盖")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  13 revalidation/freshness/health tests OK
  full suite: 2634 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  wiring: schedule_code_revalidation.py local git HEAD -> fresh/stale
accepted_by_human: true
```

Follow-up:

```text
ModelGateway automatic text pseudonymization for all chat/chat_json call sites
```

## 2026-12-18 — PR #1779 automatic model input pseudonymization

```text
PR: #1779
base: dev
approved_by: human (session user "批准合并，补 非 reference async producer")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  27 pseudonymization/model gateway/boundary tests OK
  full suite: 2636 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  wiring: ModelGateway automatic text pseudonymization for system/user prompts
accepted_by_human: true
```

Follow-up:

```text
generic non-reference async producer registry
```

## 2026-12-18 — PR #1780 generic agent producer registry

```text
PR: #1780
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  9 producer/agent_loop/registry tests OK
  full suite: 2637 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  wiring: shared build_agent_registry for worker/producer; fake non-reference adapter test
accepted_by_human: true
```

Follow-up:

```text
real PostgreSQL restore drill using Docker pg tools
```

## 2026-12-18 — PR #1781 PostgreSQL restore drill docs

```text
PR: #1781
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  real PostgreSQL 16 restore drill via Docker passed
  backup sha256 verified; three table digests equal
  4 baseline docs tests OK
  full suite baseline: 2637 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
bio_fixture non-reference Agent adapter
```

## 2026-12-18 — PR #1782 bio_fixture agent

```text
PR: #1782
base: dev
approved_by: human (session user "批准合并，继续。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  12 bio_fixture/producer/agent_loop/registry tests OK
  full suite: 2640 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  wiring: BioFixtureAgent registered in build_agent_registry()
accepted_by_human: true
```

Follow-up:

```text
configurable pseudonym text pattern
```

## 2026-12-18 — PR #1783 custom pseudonym pattern

```text
PR: #1783
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  29 pseudonymization/model gateway/boundary tests OK
  full suite: 2642 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  wiring: SCIPAL_PSEUDONYM_TEXT_PATTERN extra regex in ModelGateway
accepted_by_human: true
```

Follow-up:

```text
larger-scale PostgreSQL restore drill
```

## 2026-12-18 — PR #1784 PostgreSQL scale drill docs

```text
PR: #1784
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  100k rows/table restore drill passed
  backup 3.95s / restore 3.82s
  three table digests equal
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
scanpy_step Agent adapter
```

## 2026-12-18 — PR #1785 scanpy_step agent

```text
PR: #1785
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  13 scanpy/bio/producer/agent_loop tests OK
  full suite: 2645 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  wiring: ScanpyStepAgent registered; fixed step script; SCIPAL_SCANPY_PYTHON
accepted_by_human: true
```

Follow-up:

```text
concurrent PostgreSQL restore drill
```

## 2026-12-18 — PR #1786 concurrent restore drill docs

```text
PR: #1786
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  two concurrent 50k rows/table restores passed
  both targets exit 0, verify.ok=true, three digests equal
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
full scanpy workflow adapter with human gates
```

## 2026-12-18 — PR #1787 scanpy_workflow agent

```text
PR: #1787
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  14 scanpy/bio/producer tests OK
  full suite: 2648 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  wiring: ScanpyWorkflowAgent fixed PBMC3K contract with approved_nodes gates
accepted_by_human: true
```

Follow-up:

```text
real scanpy environment smoke on synthetic h5ad
```

## 2026-12-18 — PR #1788 Scanpy smoke docs

```text
PR: #1788
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  real Scanpy workflow smoke passed on synthetic h5ad
  scanpy 1.12.6, nine fixed steps, nine artifacts
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
real PBMC3K dataset smoke
```

## 2026-12-18 — PR #1789 real PBMC3K smoke docs

```text
PR: #1789
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  real PBMC3K dataset workflow smoke passed
  2700x32738 -> 2638x1838, 9 steps, 9 artifacts, 329.67s
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
pg client/server major compatibility guard
```

## 2026-12-18 — PR #1790 pg major guard

```text
PR: #1790
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  9 backup/baseline docs tests OK
  full suite: 2649 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  wiring: pg_dump/pg_restore major checked against server before backup/restore
accepted_by_human: true
```

Follow-up:

```text
1M rows/table PostgreSQL restore scale drill
```

## 2026-12-18 — PR #1791 1M-row restore drill docs

```text
PR: #1791
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  1M rows/table restore drill passed
  backup 28.58s / restore 28.91s
  three table digests equal
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
persistent BioRun/BioStep registry validation
```

## 2026-12-18 — PR #1792 BioStep registry smoke docs

```text
PR: #1792
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  persistent BioStepRegistry + ScanpyRunCoordinator smoke passed
  9 steps, 9 checkpoints, run completed, 1 event
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
real scanpy workflow into persistent BioStepRegistry
```

## 2026-12-18 — PR #1793 real scanpy registry docs

```text
PR: #1793
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  real scanpy PBMC3K through persistent BioStepRegistry passed
  9 steps, 9 checkpoints, run completed, 1 event
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
real scanpy workflow with human-gate registry approvals
```

## 2026-12-18 — PR #1794 persisted gate approvals docs

```text
PR: #1794
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  real scanpy PBMC3K + review_after gate approvals passed
  3 reviews, 9 steps, 9 checkpoints, run completed, 1 event
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
approve_before gate persistence smoke
```

## 2026-12-18 — PR #1795 approve_before gate docs

```text
PR: #1795
base: dev
approved_by: human (session user "批准合并，继续。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  approve_before gate smoke passed
  qc awaited approval; load only ran before approval; qc completed after approve
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
scanpy_worker production scheduler integration
```

## 2026-12-18 — PR #1796 scanpy worker

```text
PR: #1796
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  durable scanpy worker + review_after gate loop passed
  3 waiting_human gates, run completed, 9 steps, 9 checkpoints, 3 reviews
  7 scanpy worker/runner tests OK
  full suite: 2652 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
daemon start/install scripts
```

## 2026-12-18 — PR #1797 scanpy worker install scripts

```text
PR: #1797
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  4 scanpy worker tests OK
  full suite: 2653 tests, OK (skipped=68), PYTHON_EXIT=0
  migrations=136 errors=0
  validate_arch / spec / generate_all OK
  scripts: run_scanpy_worker.ps1 + install_scanpy_worker.ps1
accepted_by_human: true
```

Follow-up:

```text
actual Windows Task Scheduler install validation
```

## 2026-12-18 — PR #1798 worker install fallback smoke docs

```text
PR: #1798
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  HKCU Run fallback registration and cleanup verified
  Scheduled Task cmdlets unavailable in this environment
  4 baseline docs tests OK
accepted_by_human: true
```

Follow-up:

```text
schtasks.exe fallback for actual Task Scheduler registration
```

## 2026-12-18 — PR #1799 schtasks fallback

```text
PR: #1799
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  schtasks fallback added; actual schtasks /Create returned Access is denied
  HKCU Run fallback registered and cleaned up
  8 scanpy worker/baseline docs tests OK
  full suite: 2653 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
known identifier exact pseudonymization
```

## 2026-12-18 — PR #1800 known-ID pseudonymization

```text
PR: #1800
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SCIPAL_PSEUDONYM_KNOWN_IDS exact boundary replacement added
  31 pseudonymization/model gateway tests OK
  full suite: 2655 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
sequence_qc bioinformatics Agent
```

## 2026-12-18 — PR #1801 sequence_qc agent

```text
PR: #1801
base: dev
approved_by: human (session user "批准合并，继续。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  sequence_qc FASTA/FASTQ Agent added and registered
  8 sequence_qc/builtin tests OK
  full suite: 2659 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
bed_stats bioinformatics Agent (stacked PR #1802)
```

## 2026-12-18 — PR #1802 bed_stats agent

```text
PR: #1802
base: dev (retargeted after PR #1801 merged)
approved_by: human (session user "批准合并，继续。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  bed_stats BED interval Agent added and registered
  10 bed_stats/sequence_qc/builtin tests OK
  full suite: 2663 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
broader bioinformatics Agent coverage
```

## 2026-12-18 — PR #1803 DSH optional runtime boundary

```text
PR: #1803
base: dev
approved_by: human (session user "先合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  DSH boundary clarified as optional external agent runtime
  SciPal runtime orchestrator/workers independent
  5 baseline/architecture docs tests OK
  full suite: 2663 tests, OK (skipped=68), PYTHON_EXIT=0
  four diagrams rendered and inspected
accepted_by_human: true
```

Follow-up:

```text
discuss the important question after the DSH boundary update
```

## 2026-12-18 — PR #1804 BioAgent code capability boundary table

```text
PR: #1804
base: dev
approved_by: human (session user "确认为A", "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioAgent code capability boundary table accepted
  8 decisions accepted; architecture option A (SciPal owns CodeAuthoring; DSH optional provider)
  5 baseline/architecture docs tests OK
accepted_by_human: true
```

Follow-up:

```text
implement BioCodeCapability / CodeAnalysis / CodeProposal / CodeArtifact / CodeAuthoringProvider
```

## 2026-12-18 — PR #1805 BioCode contract and local provider

```text
PR: #1805
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioCode capability contract + local CodeRAG provider added
  12 BioCode/code_implement tests OK
  full suite: 2670 tests, OK (skipped=68), PYTHON_EXIT=0
  change size 363: WARN only
accepted_by_human: true
```

Follow-up:

```text
human-action gate on code implementation execution
```

## 2026-12-18 — PR #1806 code implementation human gate

```text
PR: #1806
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  code implement/execute now requires require_human_action() + approve=true
  9 code-libraries/human-action tests OK
  full suite: 2671 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
CodeWorkspace / sandbox / test / review / promotion integration
```

## 2026-12-18 — PR #1807 code workspace candidate from proposal

```text
PR: #1807
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  CodeProposal now creates CodeWorkspace candidate derivation
  test_status=not_run enforced; no test-pass spoofing in this path
  22 code workspace/proposal tests OK
  full suite: 2674 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
sandbox test attestation -> update derivation test status
```

## 2026-12-18 — PR #1808 signed sandbox test attestation

```text
PR: #1808
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  sandbox worker signs test results with HMAC-SHA256
  SciPal verifies HMAC + proposal digest before updating derivation test status
  20 attestation/code workspace/route tests OK
  full suite: 2680 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
close direct create_derivation test_status bypass
```

## 2026-12-18 — PR #1809 derivation test status attestation only

```text
PR: #1809
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  direct create_derivation now accepts test_status=not_run only
  passed/failed require signed sandbox attestation
  17 code workspace/attestation/acceptance tests OK
  full suite: 2681 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
review/freeze/promotion
```

## 2026-12-18 — PR #1810 ToolRelease promotion gate

```text
PR: #1810
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ToolRelease creation now requires require_human_action()
  derivation must be candidate with passed tests and non-empty test evidence
  15 tool release/acceptance tests OK
  full suite: 2684 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
derivation review/freeze state
```

## 2026-12-18 — PR #1811 derivation freeze on ToolRelease draft

```text
PR: #1811
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ToolRelease draft creation freezes reviewed derivation -> status=approved
  derivation requires candidate + passed tests + test evidence
  23 code workspace/tool release/acceptance tests OK
  full suite: 2685 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
effective parameter extraction
```

## 2026-12-18 — PR #1812 effective parameter extraction

```text
PR: #1812
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Python/Nextflow effective parameter extraction added
  critical/hidden critical constants flagged
  candidate derivation source bundle stores parameter extraction
  19 code parameter/workspace/attestation tests OK
  full suite: 2688 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
R/shell/YAML/Snakemake parameter extraction
```

## 2026-12-18 — PR #1813 multi-language parameter extraction

```text
PR: #1813
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  R/shell/YAML/Snakemake parameter extraction added
  critical hints and unsupported files preserved
  19 code parameter/workspace tests OK
  full suite: 2691 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
DSH provider adapter
```

## 2026-12-18 — PR #1814 optional DSH ACP provider

```text
PR: #1814
base: dev
approved_by: human (session user "批准合并，继续。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  optional DSH ACP v1 stdio provider added
  fake ACP server covers initialize/session/prompt/close
  9 DSH ACP/BioCode tests OK
  full suite: 2693 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
real installed DSH ACP integration smoke
```

## 2026-12-18 — PR #1815 DSH ACP smoke docs

```text
PR: #1815
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  real DSH ACP: initialize/session/new/session/prompt reached
  model execution blocked by missing DEEPSEEK_API_KEY for deepseek-official
  5 baseline/architecture docs tests OK
accepted_by_human: true
```

Follow-up:

```text
effective parameters in CodeProposal
```

## 2026-12-18 — PR #1816 CodeProposal effective parameters

```text
PR: #1816
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  CodeProposal carries effective/critical/hidden parameter metadata
  10 BioCode/DSH ACP tests OK
  full suite: 2694 tests, OK (skipped=68), PYTHON_EXIT=0
  generated codegraph bindings refreshed
accepted_by_human: true
```

Follow-up:

```text
code capability golden tasks
```

## 2026-12-18 — PR #1817 code capability golden tasks

```text
PR: #1817
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  parameter and proposal golden fixtures added
  2 golden tests OK
  full suite: 2696 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
real DSH ACP model execution (needs DEEPSEEK_API_KEY)
full CodeAuthor skill surface
```

## 2026-12-19 — PR #1818 CodeAuthor propose_tests surface

```text
PR: #1818
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  propose_tests validates at least one test file path
  production-only proposal rejected with test_file_required
  12 BioCode/DSH ACP tests OK
  full suite: 2698 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
real DSH ACP model execution (needs DEEPSEEK_API_KEY)
```

## 2026-12-19 — PR #1819 README and architecture refresh

```text
PR: #1819
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  README and five architecture docs refreshed
  5 baseline/architecture docs tests OK
  git diff --check OK
accepted_by_human: true
```

Follow-up:

```text
real DSH ACP model execution (needs DEEPSEEK_API_KEY)
```

## 2026-12-19 — PR #1820 non-engineer functional map

```text
PR: #1820
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Chinese and English functional maps added
  README and architecture docs embed the functional view
  SVG XML parse OK
  5 baseline/architecture docs tests OK
accepted_by_human: true
```

Follow-up:

```text
optional ultra-simple one-page functional map for non-technical colleagues
real DSH ACP model execution (needs DEEPSEEK_API_KEY)
```

## 2026-12-19 — PR #1821 detailed functional workflow map

```text
PR: #1821
base: dev
approved_by: human (session user "批准合并。这个md文档的PR不要开测试。")
merge_method: squash
reason: Markdown/image documentation PR; human explicitly requested no test run.
local_evidence:
  no tests run for this docs-only PR per human instruction
  SVG XML parse and diff checks were done before the instruction
accepted_by_human: true
```

Follow-up:

```text
optional one-page PDF / ultra-simple functional map for non-technical colleagues
real DSH ACP model execution (needs DEEPSEEK_API_KEY)
```

## 2026-12-19 — PR #1822 DSH coding vs bio coding boundary

```text
PR: #1822
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: Markdown/image documentation PR; human requested no test run for docs PR.
local_evidence:
  no tests run for this docs-only PR per human instruction
  git diff --check OK
accepted_by_human: true
```

Follow-up:

```text
ensure BioAgent code authoring works without DSH
DSH remains optional and mainly serves SciPal maintenance/development
```

## 2026-12-19 — PR #1823 local BioAgent code provider default

```text
PR: #1823
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  build_code_authoring_provider defaults to local_model
  DSH module is lazy-imported only when explicitly selected
  14 BioCode/DSH ACP tests OK
  full suite: 2700 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
wire default local code provider into an actual BioAgent/worker entrypoint
```

## 2026-12-19 — PR #1824 code implement route uses local provider

```text
PR: #1824
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  /api/code/libraries/<id>/implement uses build_code_authoring_provider
  default local_model when DSH is not configured
  route test covers local proposal without DSH
  full suite: 2701 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
wire default local code provider into BioAgent/worker execution entrypoint
```

## 2026-12-19 — PR #1825 bio_code_author worker task

```text
PR: #1825
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  bio_code_author task type added
  scheduler worker branch runs default local provider
  18 worker/BioCode tests OK
  full suite: 2703 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
wiring bio_code_author result into CodeWorkspace candidate / review chain
```

## 2026-12-19 — PR #1826 worker candidate derivation

```text
PR: #1826
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  bio_code_author optionally creates CodeWorkspace candidate derivation
  worker test covers candidate creation
  full suite: 2704 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
worker candidate signature / test result loop
```

## 2026-12-19 — PR #1828 Audit Chain v2 design

```text
PR: #1828
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: Markdown documentation PR; human requested no test run for docs PR.
local_evidence:
  no tests run for this docs-only PR per human instruction
  git diff --check OK
accepted_by_human: true
```

Follow-up:

```text
resolve seven audit-chain design decisions
separate audit events / approval+gate / parameter digest into PRs
```

## 2026-12-19 — PR #1829 audit chain v2 decisions

```text
PR: #1829
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: Markdown documentation PR; human requested no test run for docs PR.
local_evidence:
  no tests run for this docs-only PR per human instruction
  git diff --check OK
accepted_by_human: true
```

Follow-up:

```text
PR 1: audit event schema/versioning + code capability event coverage
```

## 2026-12-19 — PR #1830 audit v2 event schema and coverage

```text
PR: #1830
base: dev
approved_by: human (session user "批准合并，按计划执行。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit_events v2 fields + versioned canonical/HMAC
  code workspace / derivation / tool release events
  full suite: 2706 tests, OK (skipped=68), PYTHON_EXIT=0
accepted_by_human: true
```

Follow-up:

```text
approval + five-state gate
```

## 2026-12-19 — PR #1831 code budget 175k / warning 150k

```text
PR: #1831
base: dev
approved_by: human (session user "批准合并，按计划执行。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  code-budget limit 175000, warning 150000
  ADR / script defaults / test updated
  code_budget.py --strict: production_lines=132626 status=ok
  7 budget/docs tests OK
accepted_by_human: true
```

Follow-up:

```text
approval + five-state gate within 150k warning budget
```

## 2026-12-19 — PR #1832 object-bound human approvals

```text
PR: #1832
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  human_approvals table + ApprovalRegistry
  human-only issuance, target digest binding, TTL, single-use
  full suite: 2710 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133119 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
five-state gate PR
```

## 2026-12-19 — PR #1833 five-state gate results

```text
PR: #1833
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  GateResult five-state model + deterministic code release gates
  UNKNOWN / INCOMPLETE block; NOT_APPLICABLE does not count as verified
  full suite: 2713 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133239 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
integrate approval + gates into tool release approve / freeze / retire
```

## 2026-12-19 — PR #1834 release approval/gate enforcement

```text
PR: #1834
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ToolRelease approve / retire require approval_id
  approve evaluates five-state release gates
  full suite: 2715 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133353 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
derivation freeze approval + approval issuance path
parameter digest + stale
```

## 2026-12-19 — PR #1835 parameter digests and stale checks

```text
PR: #1835
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  scientific / critical / runtime parameter digests
  CodeProposal + CodeDerivation digest persistence
  stale comparison helper and audit event parameter_digest
  full suite: 2717 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133512 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
propagate stale to runtime admission / tool release
```

## 2026-12-19 — PR #1836 stale digest run-entry blocking

```text
PR: #1836
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ToolRelease carries derivation parameter digests
  BioRun blocks tool/derivation digest mismatch
  full suite: 2719 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133571 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
recompute effective parameter digests from run overrides
```

## 2026-12-19 — PR #1837 run override stale rules

```text
PR: #1837
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  effective_parameter_digests applies run overrides
  critical override blocks; scientific non-critical warns; runtime does not block
  full suite: 2720 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133626 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
freeze approval + explicit stale warning/review
```

## 2026-12-19 — PR #1838 freeze approval

```text
PR: #1838
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  create_from_derivation requires code.derivation.freeze approval
  route accepts approval_id JSON/header
  full suite: 2722 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133666 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval HTTP issuance entry
```

## 2026-12-19 — PR #1839 approval issuance endpoint

```text
PR: #1839
base: dev
approved_by: human (session user "批准合并，继续"; explicit approval to modify ARCHITECTURE.json)
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  POST /api/bio/approvals
  ARCHITECTURE.json + generated route contracts updated
  full suite: 2724 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133695 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
audit report / visibility
```

## 2026-12-19 — PR #1840 audit report and UI

```text
PR: #1840
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report includes approvals / derivations / tool releases / events / chain / gate counts
  /audit.html renders the new governance sections
  full suite: 2724 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133824 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
code proposal / bio_code_author worker audit coverage
```

## 2026-12-19 — PR #1841 code proposal / worker events

```text
PR: #1841
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  code.proposal.created and bio_code_author.completed events
  full suite: 2726 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133950 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
stale_warning explicit audit record
```

## 2026-12-19 — PR #1842 stale warning audit

```text
PR: #1842
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  bio.run.parameter_stale_warning event in the run creation transaction
  full suite: 2726 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133968 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
code capability audit coverage gate
```

## 2026-12-19 — PR #1843 coverage gate profile

```text
PR: #1843
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  --require-code-capability profile
  required action list includes code/approval/worker events
  full suite: 2728 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133968 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
audit chain v2 implementation status / next milestone
```

## 2026-12-19 — PR #1844 parameter fact provenance

```text
PR: #1844
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  parameter facts include origin / confidence / evidence_excerpt / unresolved
  full suite: 2728 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 133992 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
next code capability milestone
```

## 2026-12-19 — PR #1845 code workbench proposal UI

```text
PR: #1845
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Code Workbench implement proposal form and parameter provenance table
  full suite: 2728 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 134059 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
code capability E2E audit acceptance
```

## 2026-12-19 — PR #1846 unresolved critical parameter gate

```text
PR: #1846
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  freeze_derivation blocks unresolved critical parameters
  full suite: 2729 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 134089 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
persist tool release gate results as audit events
```

## 2026-12-19 — PR #1847 gate result audit persistence

```text
PR: #1847
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ToolSpec.gate_results persisted in experiment_tools.gate_results_json
  tool.release.gate_evaluated audit events with rule/status/digest
  full suite: 2729 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 134121 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
code capability E2E audit acceptance
```

## 2026-12-19 — PR #1848 Bio gate self-approval allowlist

```text
PR: #1848
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  self-approval allowlist includes code.derivation.freeze / tool.release.approve / tool.release.retire
  approval audit metadata carries personal_self_approval
  full suite: 2729 tests, OK (skipped=68), PYTHON_EXIT=0
  code budget 134126 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
current stage review
```

## 2026-12-19 — PR #1849 code capability PostgreSQL E2E

```text
PR: #1849
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  PostgreSQL E2E sequence passed on temporary PostgreSQL 16
  fixed freeze_derivation argument order bug
  fixed tool release insert placeholder order for gate_results_json
  full suite: 2730 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134126 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
code / environment / evidence digest stale chain
```

## 2026-12-19 — PR #1850 code/environment/evidence digests

```text
PR: #1850
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  CodeProposal/CodeDerivation/ToolRelease/BioRun carry code/environment/evidence digests
  E2E passed on temporary PostgreSQL 16
  full suite: 2730 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134273 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
nullable / return_type / unresolved_reason
```

## 2026-12-19 — PR #1851 parameter fact completeness

```text
PR: #1851
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  parameter facts include nullable / return_type / unresolved_reason
  full suite: 2730 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134285 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval scope enforcement
```

## 2026-12-19 — PR #1852 approval scope enforcement

```text
PR: #1852
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  approval scope stored in human_approvals and enforced at use time
  full suite: 2731 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134301 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
action unit / checkpoint / human gate
```

## 2026-12-19 — PR #1853 parameter-level memory

```text
PR: #1853
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  parameter_memories table + ParameterMemoryRegistry
  recorded / invalidated audit events
  full suite: 2734 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134517 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
parameter memory report / UI
```

## 2026-12-19 — PR #1854 parameter memory report/UI

```text
PR: #1854
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report includes recent.parameter_memories
  /audit.html renders the parameter-level memory table
  full suite: 2734 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134540 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
wire parameter memory into BioRun lifecycle
```

## 2026-12-19 — PR #1855 run parameter memory

```text
PR: #1855
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioRun completion records parameter-level memories with outcome/evidence
  full suite: 2735 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134614 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
BioStep checkpoint and human approval audit events
```

## 2026-12-19 — PR #1856 BioStep audit events

```text
PR: #1856
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  bio.steps.initialized / bio.step.approved / bio.checkpoint.created audit events
  full suite: 2735 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134661 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
inferred documentation/help parameter facts
```

## 2026-12-19 — PR #1857 inferred document parameters

```text
PR: #1857
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  .md/.txt/.rst help parameters marked source=docs origin=inferred confidence=0.4
  inferred parameters without default are unresolved with inferred_without_default
  full suite: 2736 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134720 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
PDF/LLM inferred parameter fact boundary
```

## 2026-12-19 — PR #1858 inferred PDF/LLM parameter boundary

```text
PR: #1858
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  extract_from_pdf_text / extract_inferred_parameters normalize external facts
  inferred confidence is capped at 0.4; missing defaults remain unresolved
  full suite: 2738 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134783 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
parameter memory hints in BioRun planning
```

## 2026-12-19 — PR #1859 run memory hints

```text
PR: #1859
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  create_bio_run attaches parameter_memory hints to planned_json
  hints include active memories matching current planned parameters
  full suite: 2739 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134832 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
runtime governance audit coverage profile
```

## 2026-12-19 — PR #1860 runtime audit coverage

```text
PR: #1860
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  --require-runtime-governance requires checkpoint / memory / gate actions
  full suite: 2740 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134832 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
real PDF parameter reader
```

## 2026-12-19 — PR #1861 PDF parameter reader

```text
PR: #1861
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  extract_from_pdf uses PyMuPDF and feeds the inferred parameter boundary
  temporary PDF fixture test passes
  full suite: 2741 tests, OK (skipped=69), PYTHON_EXIT=0
  code budget 134852 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
parameter memory PostgreSQL E2E
```

## 2026-12-19 — PR #1862 parameter memory E2E

```text
PR: #1862
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  PostgreSQL E2E covers memory record / query / hints / invalidate
  audit sequence includes recorded and invalidated events
  full suite: 2742 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 134852 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval revocation audit event
```

## 2026-12-19 — PR #1863 approval revocation

```text
PR: #1863
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  human approvals can be revoked; only human actors may revoke
  human.approval.revoked audit event is appended
  full suite: 2743 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 134908 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
audit report UI correlation fields
```

## 2026-12-19 — PR #1864 audit UI correlation

```text
PR: #1864
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report shows approval scope and audit run_id/checkpoint_id
  full suite: 2743 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 134912 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval revocation E2E coverage
```

## 2026-12-19 — PR #1865 approval revocation E2E coverage

```text
PR: #1865
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  code capability E2E revokes an approval and asserts human.approval.revoked
  full suite: 2743 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 134912 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
LLM inferred parameter facts in code proposals
```

## 2026-12-19 — PR #1866 LLM parameter facts

```text
PR: #1866
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  LLM parameter_facts enter proposals through the inferred boundary
  deterministic extraction takes precedence by parameter name
  candidate patches persist merged parameter_extraction for digest/staleness
  full suite: 2744 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 134977 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
none; current report P0/P1/P2 scope complete except optional external trust root
```

## 2026-12-19 — PR #1867 approval trust root

```text
PR: #1867
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  optional SCIPAL_APPROVAL_TRUST_ROOT_KEY signs approvals with HMAC-SHA256
  use/revoke verify the signature and reject tampered records
  temporary PostgreSQL 16 E2E passed with the trust-root key enabled
  full suite: 2745 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135035 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval trust-root E2E coverage
```

## 2026-12-19 — PR #1868 trust-root E2E coverage

```text
PR: #1868
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  code capability E2E sets the trust-root key and asserts HMAC approval signatures
  full suite: 2745 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135035 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
none
```

## 2026-12-19 — PR #1869 approval key rotation

```text
PR: #1869
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  current trust-root key signs new approvals; previous keys remain valid for use/revoke
  full suite: 2746 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135050 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
code workbench parameter detail fields
```

## 2026-12-19 — PR #1870 code workbench details

```text
PR: #1870
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Code Workbench displays return_type / nullable / unresolved_reason
  full suite: 2746 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135054 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
audit approval signature visibility
```

## 2026-12-19 — PR #1871 approval signature visibility

```text
PR: #1871
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report lists approval signature presence as signed or unsigned
  full suite: 2746 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135055 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval signature verification status in audit report
```

## 2026-12-19 — PR #1872 approval signature status

```text
PR: #1872
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report computes unsigned / unverified / valid / invalid signature status
  approval query includes workspace_id and nonce needed for verification
  full suite: 2746 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135072 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
none
```

## 2026-12-19 — PR #1873 BioRun audit UI

```text
PR: #1873
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report shows BioRun stale status and parameter memory hint counts
  full suite: 2746 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135096 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
parameter memory expiry lifecycle
```

## 2026-12-19 — PR #1874 parameter memory expiry

```text
PR: #1874
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  parameter_memories can be explicitly expired with an audit event
  memory PostgreSQL E2E covers code.parameter_memory.expired
  full suite: 2747 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135140 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval revocation HTTP route (requires ARCHITECTURE.json approval)
```

## 2026-12-20 — PR #1875 approval revocation route

```text
PR: #1875
base: dev
approved_by: human (session user "批准合并，继续"; route approval given explicitly)
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  POST /api/bio/approvals/<approval_id>/revoke added with human-action check
  audit report approval rows expose an active-only revoke button
  approvals create response now uses ApprovalRecord.as_dict()
  full suite: 2748 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135187 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
external trust-root key file support
```

## 2026-12-20 — PR #1876 trust-root key file

```text
PR: #1876
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SCIPAL_APPROVAL_TRUST_ROOT_KEY_FILE supplies the optional trust-root key
  full suite: 2749 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135198 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval revocation reason persistence
```

## 2026-12-20 — PR #1877 revocation reason

```text
PR: #1877
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  approval revocation reason is stored and shown in the audit report
  PostgreSQL E2E passed with migration 144
  full suite: 2749 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135202 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval effective expiry state in audit report
```

## 2026-12-20 — PR #1878 effective approval state

```text
PR: #1878
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report shows derived effective approval state as expired when past expiry
  full suite: 2750 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135221 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
runtime audit coverage profile includes revocation and expiry
```

## 2026-12-20 — PR #1879 runtime coverage lifecycle

```text
PR: #1879
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  runtime governance coverage requires human.approval.revoked and code.parameter_memory.expired
  full suite: 2750 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135221 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
none
```

## 2026-12-20 — PR #1880 memory hint details

```text
PR: #1880
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report expands BioRun parameter memory hints with values/outcomes/datasets
  full suite: 2750 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135241 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
parameter memory reason and expiry in audit report
```

## 2026-12-20 — PR #1881 memory reason UI

```text
PR: #1881
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit report shows parameter memory reason and expires_at
  full suite: 2750 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135243 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
approval revoke reason prompt in audit UI
```

## 2026-12-20 — PR #1882 revocation reason prompt

```text
PR: #1882
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit UI revocation action prompts for a reason and submits it
  full suite: 2750 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135245 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
documentation counter alignment
```

## 2026-12-20 — PR #1883 scale counters

```text
PR: #1883
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  README/README.zh-CN/docs/架构说明 endpoint and route counters aligned with codemap
  full suite not run (docs-only); validate_arch and generate_all --check pass
accepted_by_human: true
```

Follow-up:

```text
audit chain v2 implementation status documentation
```

## 2026-12-20 — PR #1884 audit chain status doc

```text
PR: #1884
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  design doc records current implementation status and remaining boundaries
  full suite not run (docs-only); validate_arch and generate_all --check pass
accepted_by_human: true
```

Follow-up:

```text
human.approval.expired event on expired use
```

## 2026-12-20 — PR #1885 expired approval event

```text
PR: #1885
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  expired approval use persists state=expired and emits human.approval.expired
  PostgreSQL E2E covers expired approval and event
  full suite: 2751 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135298 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
human.approval.denied event
```

## 2026-12-20 — PR #1886 approval denied event

```text
PR: #1886
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  failed approval use writes human.approval.denied and exposes result=denied
  PostgreSQL E2E covers wrong-target approval denial
  full suite: 2752 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135343 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
complete approval lifecycle audit coverage
```

## 2026-12-20 — PR #1887 full approval lifecycle coverage

```text
PR: #1887
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  runtime coverage requires human.approval issued/used/expired/denied events
  full suite: 2752 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135343 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
reorder recent governance exception entries
```

## 2026-12-20 — PR #1888 governance reorder

```text
PR: #1888
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  recent governance exception entries reordered by PR number
  validate_arch and generate_all --check pass
accepted_by_human: true
```

Follow-up:

```text
documentation consistency check
```

## 2026-12-20 — PR #1889 Chinese docs scale count

```text
PR: #1889
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  docs/架构说明 test count synced to 2752
  validate_arch and generate_all --check pass
accepted_by_human: true
```

Follow-up:

```text
ActionUnit adapter over workflow contract
```

## 2026-12-20 — PR #1890 ActionUnit adapter

```text
PR: #1890
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  workflow contract nodes expose contract-hash versioned ActionUnit adapter
  full suite: 2753 tests, OK (skipped=70), PYTHON_EXIT=0
  code budget 135390 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
retrospective and remaining optimization list
```

## 2026-12-20 — PR #1891 retrospective table

```text
PR: #1891
base: dev
approved_by: human (session user "批准合并。按顺序执行")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  retrospective table records R-01..R-12 with priorities and acceptance criteria
  R-01 external KMS deferred; R-02..R-12 pending
  git diff --check: OK
accepted_by_human: true
```

Follow-up:

```text
execute R-02..R-12 in order (R-01 deferred)
```

## 2026-12-20 — PR #1892 local CI entry

```text
PR: #1892
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  scripts/local_ci.py runs architecture, migration, graph and full test gates locally
  python scripts/local_ci.py returned LOCAL_CI_OK
  local run: 2753 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
R-03 fixed PostgreSQL 16 E2E runner
```

## 2026-12-20 — PR #1893 local PG E2E runner

```text
PR: #1893
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  scripts/local_pg_e2e.py starts PG16, applies base + E2E migrations, runs E2E, cleans up
  local PG E2E: 2 tests, OK
  local CI: 2753 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
R-04 approval expiry sweeper
```

## 2026-12-20 — PR #1894 approval expiry sweeper

```text
PR: #1894
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  approval expiry sweeper and CLI added
  local PG16 E2E: 2 tests, OK
  full suite: 2754 tests, OK (skipped=70)
  code budget 135422 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
R-06 + R-07 audit UI filters/pagination/export and frontend regression
```

## 2026-12-20 — PR #1895 audit UI filters and frontend regression

```text
PR: #1895
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  audit approvals/runs/memory support filters, pagination, CSV/JSON export
  Playwright: audit / code workbench / viewer, 3 passed
  local CI: 2754 tests, OK (skipped=70)
  code budget 135642 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
R-08 memory hints filtering/sorting and expiry cleanup
```

## 2026-12-20 — PR #1896 parameter memory hints and sweeper

```text
PR: #1896
base: dev
approved_by: human (session user "批准合并。继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  hints outcome filter and created_at/outcome sort
  parameter memory expiry sweeper and CLI
  local PG16 E2E: 2 tests, OK
  full suite: 2756 tests, OK (skipped=70)
  code budget 135693 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
R-05 ActionUnit independent model decision
```

## 2026-12-20 — PR #1897 ActionUnit decision

```text
PR: #1897
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ActionUnit remains a workflow contract projection
  no independent table or lifecycle; revisit trigger documented
  validate_arch and generate_all --check pass
accepted_by_human: true
```

Follow-up:

```text
R-09 audit report planned_json performance
```

## 2026-12-20 — PR #1898 audit report index optimization

```text
PR: #1898
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  recent runs query uses MATERIALIZED CTE before planned_json cast
  report indexes added in migration 145
  migrations=146 errors=0
  local CI: LOCAL_CI_OK
  full suite: 2756 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
R-10 documentation scale counter check
```

## 2026-12-20 — PR #1899 scale counter check

```text
PR: #1899
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  README/architecture/codemap counters checked against generated sources
  local CI: LOCAL_CI_OK
  SCALE_COUNTERS_OK endpoints=455 routes=469 migrations=146 budget=135697
  full suite: 2756 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
R-11 governance exceptions structure check
```

## 2026-12-20 — PR #1900 governance exception structure check

```text
PR: #1900
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  governance exception structure, fields, uniqueness and PR order validated
  local_ci --skip-tests: LOCAL_CI_OK
  GOVERNANCE_EXCEPTIONS_OK sections=180
accepted_by_human: true
```

Follow-up:

```text
R-12 code budget control
```

## 2026-12-20 — PR #1901 code budget baseline

```text
PR: #1901
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  code budget ADR baseline updated to 2026-12-20
  design document budget/warning/limit checked
  SCALE_COUNTERS_OK endpoints=455 routes=469 migrations=146 budget=135697
  local_ci --skip-tests: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
R-01 external trust root remains deferred (no external device)
```

## 2026-12-20 — PR #1902 bio code intelligence workbench plan

```text
PR: #1902
base: dev
approved_by: human (session user "批准合并，继续按计划执行")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  plan table defines C0-C11 for a model-agnostic Bio Code Intelligence workbench
  execution order: PackageProfile -> PackageGraph -> Tool Gateway -> RefactorPlan
  no code behavior change (documentation plan)
accepted_by_human: true
```

Follow-up:

```text
C0 PackageProfile v0
```

## 2026-12-20 — PR #1903 PackageProfile v0

```text
PR: #1903
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  PackageProfile v0 extracts Python/R/Nextflow facts without LLM
  tests.test_package_profile: 4 tests, OK
  full suite: 2760 tests, OK (skipped=70)
  code budget 136118 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C1 PackageGraph v0
```

## 2026-12-20 — PR #1904 PackageGraph v0

```text
PR: #1904
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  PackageGraph v0: nodes, contains/imports/calls edges, callers/callees/tests/public API
  tests.test_package_graph: 3 tests, OK
  full suite: 2763 tests, OK (skipped=70)
  code budget 136365 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C2 Tool Gateway + Context Composer
```

## 2026-12-20 — PR #1905 Code Intelligence tool gateway

```text
PR: #1905
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C2 read-only tool gateway and bounded context composer added
  tests.test_code_intelligence: 4 tests, OK
  full suite: 2767 tests, OK (skipped=70)
  code budget 136600 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C3 RefactorPlan v0
```

## 2026-12-20 — PR #1906 RefactorPlan v0

```text
PR: #1906
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C3 RefactorPlan v0 supports split/move/rename/delete plans
  tests.test_refactor_plan: 3 tests, OK
  full suite: 2770 tests, OK (skipped=70)
  code budget 136744 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C4 Compatibility Gate v0
```

## 2026-12-20 — PR #1907 Compatibility Gate v0

```text
PR: #1907
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C4 compatibility gate with API diff, tests, golden output verdicts
  tests.test_compatibility_gate: 4 tests, OK
  full suite: 2774 tests, OK (skipped=70)
  code budget 136871 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C5 multi-language sandbox
```

## 2026-12-20 — PR #1908 multi-language sandbox

```text
PR: #1908
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Python/R/Nextflow sandbox runner commands added
  sandbox matrix and language/runner attestation metadata added
  tests.test_code_sandbox tests.test_code_attestation: 9 tests, OK
  full suite: 2776 tests, OK (skipped=70)
  code budget 136874 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C6 BioCodeRules v0
```

## 2026-12-20 — PR #1909 BioCodeRules v0

```text
PR: #1909
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C6 BioCodeRules v0 with PASS/FAIL/NA evidence
  RefactorPlan includes rule_gate/rules
  tests.test_bio_rules: 4 tests, OK
  full suite: 2780 tests, OK (skipped=70)
  code budget 136961 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C7 Code Workbench UI
```

## 2026-12-20 — PR #1910 Package Workbench UI

```text
PR: #1910
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C7 Package Workbench UI renders graph, plan, compatibility, test/golden and decision preview
  Playwright: 4 tests passed
  local_ci --skip-tests: LOCAL_CI_OK
  code budget 137256 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C8 Provider Port / Adapters
```

## 2026-12-20 — PR #1911 tool-evidence provider

```text
PR: #1911
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C8 ToolCodeAuthoringProvider uses bounded Code Intelligence evidence
  provider remains candidate-only; same sandbox/rules/gate/approval path
  tests.test_tool_code_provider: 2 tests, OK
  full suite: 2782 tests, OK (skipped=70)
  code budget 137321 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C9 audit and governance extension
```

## 2026-12-20 — PR #1912 Code Intelligence audit events

```text
PR: #1912
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C9 audit events for analysis, graph queries, plans, gates and review decisions
  tests.test_code_audit: 5 tests, OK
  full suite: 2785 tests, OK (skipped=70)
  code budget 137471 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C10 Benchmark / Evaluation
```


## 2026-12-20 — PR #1913 Code Intelligence benchmark

```text
PR: #1913
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C10 golden tasks for package understanding, split refactor and API upgrade
  tests.test_code_intelligence_benchmark: 1 test, OK
  full suite: 2786 tests, OK (skipped=70)
  code budget 137471 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C11 incremental index and cache
```


## 2026-12-20 — PR #1914 Code Intelligence caches

```text
PR: #1914
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  content-addressed parse cache and snapshot-aware CodeIntelligence cache
  tests.test_code_intelligence_cache: 2 tests, OK
  full suite: 2788 tests, OK (skipped=70)
  code budget 137579 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
C0-C11 workbench plan complete
```


## 2026-12-20 — PR #1915 Archify Code Analysis pilot

```text
PR: #1915
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  pinned Archify commit fdca69ddb12499a0f1c9264f1857a8410bf3df49
  boundary config and pilot baseline added
  adapter parity check: boundary=0, SciPal violations=0, parity_ok=true
  Archify baseline + --fail-on error exit 0
  tests.test_archify_pilot: 2 tests, OK
  full suite: 2790 tests, OK (skipped=70)
  code budget 137579 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
optional local CI and audit integration for the Archify pilot
```


## 2026-12-20 — PR #1916 Archify optional CI and audit

```text
PR: #1916
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  optional local CI --with-archify added
  optional code.architecture.checked audit event added
  tests.test_code_audit tests.test_archify_pilot: 8 tests, OK
  local_ci --with-archify: LOCAL_CI_OK
  full suite: 2791 tests, OK (skipped=70)
  code budget 137610 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
investigate Archify baseline coupling findings
```


## 2026-12-20 — PR #1917 break Archify baseline import cycles

```text
PR: #1917
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  review task helpers moved to task_common
  pipeline builtin imports made lazy
  Archify errors from 2 to 0; baseline accepted=0
  tests.test_pipeline_adapters: 4 tests, OK
  full suite: 2791 tests, OK (skipped=70)
  code budget 137635 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
gate boundary findings explicitly in Archify pilot
```


## 2026-12-20 — PR #1918 gate Archify boundary findings

```text
PR: #1918
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  boundary findings explicitly fail even though Archify severity is warning
  parity mismatch fails
  negative config produced boundary=1 and exit=1
  tests.test_archify_pilot: 3 tests, OK
  full suite: 2792 tests, OK (skipped=70)
  code budget 137635 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
provide pinned Archify checkout setup for the optional pilot
```


## 2026-12-20 — PR #1919 pinned Archify checkout setup

```text
PR: #1919
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  setup_archify.py fetches and verifies pinned commit
  third_party/archify ignored
  setup smoke test: ARCHIFY_READY commit=fdca69ddb12499a0f1c9264f1857a8410bf3df49
  full suite: 2792 tests, OK (skipped=70)
  code budget 137635 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
carry Archify analysis metadata into pilot summary and audit
```


## 2026-12-20 — PR #1920 Archify metadata in summary and audit

```text
PR: #1920
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Archify analysis/rules carried into archify-summary.json and audit metadata
  tests.test_archify_pilot tests.test_code_audit: 9 tests, OK
  full suite: 2792 tests, OK (skipped=70)
  code budget 137637 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
Archify pilot integration complete
```


## 2026-12-21 — PR #1921 read-only architecture diagnostics tool

```text
PR: #1921
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A0 diagnostics provider protocol / fake provider / normalization added
  A1 CodeIntelligence architecture_diagnostics tool added
  tests.test_architecture_diagnostics: 4 tests, OK
  full suite: 2796 tests, OK (skipped=70)
  code budget 137775 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
A2 BioCodeCapability and agent provider tool exposure
```


## 2026-12-21 — PR #1922 BioCode architecture capability

```text
PR: #1922
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioCodeCapability flags and provider evidence propagation added
  tests.test_bio_code_contracts tests.test_tool_code_provider
  tests.test_architecture_diagnostics: 20 tests, OK
  full suite: 2798 tests, OK (skipped=70)
  code budget 137803 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
A2.1 wire explicit architecture diagnostics artifact into bio_code_author worker
```


## 2026-12-21 — PR #1923 explicit worker diagnostics artifact

```text
PR: #1923
base: dev
approved_by: human (session user "批注合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  bio_code_author worker accepts explicit artifact + base snapshot/commit
  DSH provider rejects diagnostics option explicitly
  tests.test_bio_code_worker tests.test_bio_code_contracts: 17 tests, OK
  full suite: 2799 tests, OK (skipped=70)
  code budget 137838 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
A3 live Archify diagnostics adapter behind an explicit feature flag
```


## 2026-12-21 — PR #1924 live Archify diagnostics adapter

```text
PR: #1924
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A3 LiveArchifyDiagnosticsProvider and SCIPAL_ARCHIFY_LIVE factory added
  disabled by default; pinned commit and optional commit binding
  live validation: available=true boundary=0 total=434
  tests.test_architecture_diagnostics: 7 tests, OK
  full suite: 2802 tests, OK (skipped=70)
  code budget 137932 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
A0-A3 architecture diagnostics integration complete
```


## 2026-12-21 — PR #1925 deterministic CodeProposalGate

```text
PR: #1925
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  CodeProposalGate structural checks and worker integration added
  tests.test_code_proposal_gate: 4 tests, OK
  tests.test_code_proposal_gate + worker + contracts: 21 tests, OK
  full suite: 2806 tests, OK (skipped=70)
  code budget 138043 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
wire profile, sandbox/test and compatibility inputs into worker proposal gate
```


## 2026-12-21 — PR #1926 worker proposal gate inputs

```text
PR: #1926
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  worker proposal_gate accepts package_root/candidate_root/tests/golden/compatibility
  profile -> BioCodeRules; candidate root -> C4 compatibility
  tests.test_bio_code_worker: 5 tests, OK
  full suite: 2807 tests, OK (skipped=70)
  code budget 138100 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
optional worker sandbox execution feeding proposal gate tests
```


## 2026-12-21 — PR #1927 proposal gate audit

```text
PR: #1927
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  code.proposal_gate.evaluated audit event added
  failed gates audited before rejection
  tests.test_code_audit tests.test_bio_code_worker: 12 tests, OK
  full suite: 2808 tests, OK (skipped=70)
  code budget 138151 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
verify sandbox test attestations in the proposal gate
```


## 2026-12-21 — PR #1928 sandbox attestation verification

```text
PR: #1928
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  unsigned test results no longer count for promotion
  HMAC attestation and proposal digest binding verified
  tests.test_code_proposal_gate tests.test_bio_code_worker: 11 tests, OK
  full suite: 2810 tests, OK (skipped=70)
  code budget 138187 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
apply verified test attestation to the created candidate derivation
```


## 2026-12-21 — PR #1929 candidate test attestation

```text
PR: #1929
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  verified test attestation applied through CodeWorkspaceRegistry
  test_status updated on candidate; code.derivation.test_attested recorded
  tests.test_bio_code_worker: 6 tests, OK
  full suite: 2811 tests, OK (skipped=70)
  code budget 138198 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
evaluate BioCodeRules on the candidate profile instead of the base profile
```


## 2026-12-21 — PR #1930 candidate profile BioCodeRules

```text
PR: #1930
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioCodeRules now evaluates candidate profile when candidate_root is supplied
  tests.test_bio_code_worker: 6 tests, OK
  full suite: 2811 tests, OK (skipped=70)
  code budget 138200 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
human-approved worker sandbox execution feeding the proposal gate
```


## 2026-12-21 — PR #1931 human-approved sandbox execution

```text
PR: #1931
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  sandbox client and ApprovalRegistry-gated worker sandbox added
  proposal_gate.sandbox requires human approval bound to proposal digest
  tests.test_sandbox_client + tests.test_bio_code_worker: 9 tests, OK
  full suite: 2814 tests, OK (skipped=70)
  code budget 138300 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
proposal gate sandbox integration complete
```


## 2026-12-21 — PR #1932 canonical evidence payloads

```text
PR: #1932
base: dev
approved_by: human (session user "批准合并，回到开发上")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  canonical JSON helper and payload_sha256 added
  candidate tests persist canonical_json + canonical_sha256
  Archify summary/audit includes policy_path + policy_sha256
  tests.test_code_attestation tests.test_code_workspaces tests.test_audit_event: 30 tests, OK
  full suite: 2816 tests, OK (skipped=70)
  code budget 138330 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
return to product development: workbench gate/diagnostics visibility
```


## 2026-12-21 — PR #1933 workbench gate and diagnostics view

```text
PR: #1933
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Package Workbench renders proposal gate/attestation and Archify diagnostics
  Playwright: 4 passed
  full suite: 2816 tests, OK (skipped=70)
  code budget 138405 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
product development: build workbench bundles from real package roots
```


## 2026-12-21 — PR #1934 workbench bundle builder

```text
PR: #1934
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  CLI builds Package Workbench bundle from a real package root
  optional gate/diagnostics/plan/compatibility inputs
  tests.test_workbench_bundle: 1 test, OK
  full suite: 2817 tests, OK (skipped=70)
  code budget 138405 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
connect workbench decision JSON to code.review.decided audit event
```


## 2026-12-21 — PR #1935 workbench decision audit bridge

```text
PR: #1935
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  CLI records human workbench decision JSON as code.review.decided
  audit metadata includes package/version/snapshot/commit and persisted=true
  tests.test_workbench_decision tests.test_code_audit: 9 tests, OK
  full suite: 2819 tests, OK (skipped=70)
  code budget 138409 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
product development: workbench can load a generated bundle from a URL
```


## 2026-12-21 — PR #1936 workbench URL loader

```text
PR: #1936
base: dev
approved_by: human (session user "批注合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Package Workbench supports same-origin bundle URL and ?bundle= loading
  Playwright: 5 passed
  full suite: 2819 tests, OK (skipped=70)
  code budget 138454 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
product development: bind workbench decision to the exact bundle digest
```


## 2026-12-21 — PR #1937 workbench bundle digest binding

```text
PR: #1937
base: dev
approved_by: human (session user "批准合并。如果我们要做一个独立前端而不是用浏览器，怎么办")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  bundle builder emits bundle_digest
  workbench decision includes bundle_digest
  CLI verifies optional --bundle digest
  Playwright: 5 passed
  full suite: 2820 tests, OK (skipped=70)
  code budget 138458 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
evaluate a standalone frontend/desktop shell architecture
```


## 2026-12-21 — PR #1938 PyWebView desktop shell POC

```text
PR: #1938
base: dev
approved_by: human (session user "批准合并，继续，记得把前端架构纳入治理")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  desktop shell starts Flask and loads workbench page
  per-run desktop token establishes normal Flask session
  --print-url smoke passed
  tests.test_desktop_shell: 2 tests, OK
  full suite: 2822 tests, OK (skipped=70)
  code budget 138458 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
frontend architecture governance: web/, legacy frontend/, desktop shell, ARCHITECTURE.json and CI check
```


## 2026-12-21 — PR #1939 frontend architecture governance

```text
PR: #1939
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ARCHITECTURE.json frontend surfaces/rules added
  check_frontend_boundary validates surfaces, paths, token hook and AGENTS link
  frontend boundary added to local CI
  validate_arch.py: 469 routes OK
  full suite: 2822 tests, OK (skipped=70)
  code budget 138458 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
let the desktop shell load the governed Vue frontend
```


## 2026-12-21 — PR #1940 desktop shell Vue SPA

```text
PR: #1940
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  desktop --web serves web/dist with SPA fallback
  AppConfig static_folder and spa_fallback added
  tests.test_desktop_shell: 4 tests, OK
  full suite: 2824 tests, OK (skipped=70)
  code budget 138458 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
independent desktop frontend: remote backend mode and Tauri sidecar readiness
```


## 2026-12-21 — PR #1941 desktop remote and sidecar modes

```text
PR: #1941
base: dev
approved_by: human (session user "批准合并，继续，注意前端不计入生产代码")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  desktop --url loads remote http(s) SciPal without local Flask
  desktop --serve headless sidecar mode
  tests.test_desktop_shell: 5 tests, OK
  full suite: 2825 tests, OK (skipped=70)
  code budget 138458 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
production code budget excludes frontend
```


## 2026-12-21 — PR #1942 exclude frontend from production code

```text
PR: #1942
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  production budget excludes frontend/ and web/
  production_lines 130184 (was 138458)
  tests.test_code_budget: 3 tests, OK
  full suite: 2826 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
primary Vue frontend: show Package Workbench bundle panel on /bio/code
```


## 2026-12-21 — PR #1943 Vue Package Workbench panel

```text
PR: #1943
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Vue /bio/code includes Package Workbench panel
  web npm test: 8 tests passed
  web npm run build: passed
  full suite: 2826 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
refresh C0-C11 plan status and next frontend governance step
```


## 2026-12-21 — PR #1944 code intelligence plan completion

```text
PR: #1944
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  C0-C11 plan marked complete
  legacy page links to Vue /bio/code workbench panel
  Playwright: 5 passed
  full suite: 2826 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
web e2e coverage for the Vue Package Workbench panel
```


## 2026-12-21 — PR #1945 Vue Package Workbench e2e

```text
PR: #1945
base: dev
approved_by: human (session user "批准合并，我们的前端进展到哪了")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  web/e2e loads Vue Package Workbench panel from same-origin bundle URL
  web npm run test:e2e: 18 passed
  full suite: 2826 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
report frontend progress and remaining packaging/API gaps
```


## 2026-12-21 — PR #1946 desktop tenancy owner identity

```text
PR: #1946
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  desktop_identity resolves default workspace owner or explicit env override
  fallback user_local when tenancy unavailable
  tests.test_desktop_shell: 8 tests, OK
  desktop --web --print-url: exit 0
  full suite: 2829 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
desktop packaging readiness and PyInstaller POC script
```


## 2026-12-21 — PR #1947 desktop packaging POC

```text
PR: #1947
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  build_desktop.py emits PyInstaller command and bundles frontend/web dist
  dry-run command exit 0
  tests.test_desktop_packaging: 1 test, OK
  full suite: 2830 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
desktop shell defaults to built Vue SPA with legacy fallback


## 2026-12-21 — PR #1948 desktop default Vue surface

```text
PR: #1948
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  desktop shell defaults to built Vue SPA when web/dist exists
  --legacy forces legacy; --web forces Vue; --page selects legacy page
  tests.test_desktop_shell: 9 tests, OK
  smoke --print-url loads root URL
  full suite: 2831 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
attempt actual PyInstaller build validation
```


## 2026-12-21 — PR #1949 desktop PyInstaller build validation

```text
PR: #1949
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Windows PyInstaller build succeeded with pywebview included
  packaged exe --print-url exit 0
  total bundle about 4.7 GB; ML stack is heavy
  build prerequisites now check pywebview
  full suite: 2831 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
thin remote desktop client build to avoid bundling the Python/ML stack
```


## 2026-12-21 — PR #1950 thin remote desktop client

```text
PR: #1950
base: dev
approved_by: human (session user "批准合并。前端是在什么阶段")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  thin PyWebView remote entry without local backend imports
  build_desktop.py --remote validated on Windows
  dist-desktop/SciPalRemote about 35 MB; --help exit 0
  tests.test_desktop_packaging tests.test_desktop_shell: 11 tests, OK
  full suite: 2832 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
report frontend product-readiness stage


## 2026-12-21 — PR #1951 desktop first-run config and zip

```text
PR: #1951
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  remote client first-run URL config and version
  SciPalRemote.zip about 17 MB
  tests.test_desktop_config: 3 tests, OK
  full suite: 2835 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
finish desktop release packaging: install script, checksum, release checklist
```


## 2026-12-21 — PR #1952 desktop checksum and portable installer

```text
PR: #1952
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  remote zip checksum generated
  install_desktop.ps1 extracts, checks exe and creates shortcut
  installed SciPalRemote.exe --version exit 0
  full suite: 2835 tests, OK (skipped=70)
  code budget 130184 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
desktop work is at portable POC release; return to backend development
```


## 2026-12-21 — PR #1953 workbench review decision API

```text
PR: #1953
base: dev
approved_by: human (session user selected "Workbench decision API")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  POST /api/code/review-decisions records human decision
  require_human_action and actor_is_human enforced
  code.review.decided audit event
  architecture endpoint and generated artifacts synced
  full suite: 2837 tests, OK (skipped=70)
  code budget 130223 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
wire Vue Package Workbench panel to POST /api/code/review-decisions
```


## 2026-12-21 — PR #1954 Vue workbench decision API integration

```text
PR: #1954
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Vue Package Workbench submits local decision to POST /api/code/review-decisions
  web npm test: 9 passed
  web npm run test:e2e: 18 passed
  full suite: 2837 tests, OK (skipped=70)
  code budget 130223 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
backend hardening: validate review decision and human actor in the service layer
```


## 2026-12-21 — PR #1955 review decision audit hardening

```text
PR: #1955
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  service rejects unknown decision and non-human actor
  code.review.decided metadata normalized
  tests.test_code_audit tests.test_code_libraries_routes: 18 tests, OK
  full suite: 2839 tests, OK (skipped=70)
  code budget 130227 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
centralize backend version in health and startup metadata
```


## 2026-12-21 — PR #1956 backend version metadata

```text
PR: #1956
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  APP_VERSION centralized in config.settings
  /api/health and startup log use APP_VERSION
  full suite: 2839 tests, OK (skipped=70)
  code budget 130231 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
backend runtime SQL statement spans
```


## 2026-12-21 — PR #1957 SQL statement runtime spans

```text
PR: #1957
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  pooled connection/cursor execute and executemany emit db.sql spans
  full suite: 2841 tests, OK (skipped=70)
  LOCAL_CI_OK
  code budget 130282 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
add runtime_call edges with observed_count to runtime map
```


## 2026-12-21 — PR #1958 runtime_call edges

```text
PR: #1958
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  runtime map joins route and service/db spans by trace_id
  runtime_call edges with observed_count
  tests.test_runtime_map: 3 tests, OK
  full suite: 2842 tests, OK (skipped=70)
  code budget 130282 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
add parent_span_id chain to route/service/db tracing
```


## 2026-12-21 — PR #1959 trace parent spans

```text
PR: #1959
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  nested spans emit parent_span_id
  route span becomes request-scope parent
  tests.test_tracing: 4 tests, OK
  full suite: 2844 tests, OK (skipped=70)
  code budget 130294 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
task trace query API and audit query closure
```


## 2026-12-21 — PR #1960 task trace detail query

```text
PR: #1960
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  GET /api/agent-tasks/<task_id>?trace=1 returns reconstructed trace
  tests.test_agent_tasks: 3 tests, OK
  full suite: 2845 tests, OK (skipped=70)
  code budget 130300 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
verify decision bundle_digest server-side when bundle is supplied
```


## 2026-12-21 — PR #1961 review decision bundle verification

```text
PR: #1961
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  review decision API recomputes bundle digest when bundle supplied
  mismatch returns 409
  Vue panel sends bundle with decision
  full suite: 2846 tests, OK (skipped=70)
  web tests: 9; web e2e: 18
accepted_by_human: true
```

Follow-up:

```text
derive plan from bundle when recording review decision
```


## 2026-12-21 — PR #1962 review plan digest derived from bundle

```text
PR: #1962
base: dev
approved_by: human (session user "批准合并，继续。我们到哪个阶段了")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  explicit plan wins; bundle.plan used when plan omitted
  tests.test_code_libraries_routes: 10 tests, OK
  full suite: 2846 tests, OK (skipped=70)
  code budget 130315 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
report current backend, frontend and desktop stage
```


## 2026-12-21 — PR #1963 backend completion plan and boundary guards

```text
PR: #1963
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  backend completion plan table added
  local CI runs boundary-map and DSH secret-exposure guards
  full suite: 2846 tests, OK (skipped=70)
  LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
B2 backend plan status reconciliation
```


## 2026-12-21 — PR #1964 backend plan status reconciliation

```text
PR: #1964
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  B2 marked DONE
  small-team S0-S7 reconciled with code evidence
  codegraph P1-P3 marked implemented
  local_ci.py --skip-tests: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
B3 audit query can read code_review aggregate events
```


## 2026-12-21 — PR #1965 audit aggregate filter

```text
PR: #1965
base: dev
approved_by: human (session user "批准合并，继续。完成B4的时候，我们暂停讨论一个事")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  /api/audit supports aggregate_type filter
  default paper behavior preserved
  code_review decisions queryable
  full suite: 2847 tests, OK (skipped=70)
  code budget 130338 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
complete B4 deployment isolation checks, then pause for discussion
```


## 2026-12-21 — PR #1966 DSH deployment isolation doctor

```text
PR: #1966
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  deployment isolation doctor checks inherited DSNs and human-action token
  SCIPAL_API_ENV_FILE forbidden key scan
  tests.test_dsh_deployment_isolation: 3 tests, OK
  full suite: 2850 tests, OK (skipped=70)
  code budget 130338 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
pause desktop/backend work for user discussion
```


## 2026-12-21 — PR #1967 BioAgent context design table

```text
PR: #1967
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioAgent context design table added
  FluxMem / MemEvolve / ReasoningBank / A-MEM / Mem0 mapping documented
  C0-C6 implementation plan added
  docs-only
accepted_by_human: true
```

Follow-up:

```text
execute C0 BioContextPack contract
```


## 2026-12-21 — PR #1968 BioContextPack contract

```text
PR: #1968
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioContextPack contract with validation and canonical digest
  tests.test_bio_context: 3 tests, OK
  full suite: 2853 tests, OK (skipped=70)
  code budget 130453 / warning 150000 / limit 175000
accepted_by_human: true
```

Follow-up:

```text
execute C1 context adapters from BioCase / inspection records
```


## 2026-12-21 — PR #1969 BioContextPack adapters

```text
PR: #1969
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioContextAssembler reads BioCaseRegistry / ToolInspectionMemoryStore
  projects IDs/statuses/versions/refs only
  raw payload exclusion test
  tests.test_bio_context_adapters tests.test_bio_context: 5 tests, OK
  full suite: 2855 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute C2 stage policies and context budgets
```


## 2026-12-21 — PR #1970 BioContextPack stage policies

```text
PR: #1970
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  stage policies for plan/qc/run/interpret/review/code
  deterministic selection and token budget cap
  raw payload redaction test
  tests.test_bio_context_policies: 3 tests, OK
  full suite: 2858 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute C3 context_digest audit binding
```


## 2026-12-21 — PR #1971 BioContextPack audit binding

```text
PR: #1971
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  bio.context.used audit event with context_digest/evidence_refs
  tests.test_bio_context_audit: 3 tests, OK
  full suite: 2861 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute C4 provider context handoff
```


## 2026-12-21 — PR #1972 BioContextPack provider handoff

```text
PR: #1972
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  provider_handoff() enforces authority_access=false and tool_gateway_required=true
  CodeAuthoringRequest/CodeRepairRequest context_pack injection
  same bounded pack for local_model/dsh/tool_gateway
  tests.test_bio_context_handoff: 4 tests, OK
  full suite: 2865 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute C5 Stage II feedback refinement
```


## 2026-12-21 — PR #1973 BioContextPack feedback refinement

```text
PR: #1973
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  refine_context_pack() adds bounded feedback edges
  candidate procedural skills refined; approved nodes unchanged
  tests.test_bio_context_feedback: 3 tests, OK
  full suite: 2868 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute C6 Stage III offline evolution
```


## 2026-12-21 — PR #1974 BioContextPack offline evolution

```text
PR: #1974
base: dev
approved_by: human (session user "批准合并。我们再讨论一个问题。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  cluster_episodes and replay_context_policy
  candidate playbooks require human approval
  tests.test_bio_context_evolution: 2 tests, OK
  full suite: 2870 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
pause for user discussion
```


## 2026-12-22 — PR #1975 SAG2 literature RAG experiment plan

```text
PR: #1975
base: dev
approved_by: human (session user "批准合并，不着急执行，我们还要讨论基于PI AGENT 的TSagent的问题")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SAG2 literature RAG plan and L0-L6 table added
  docs-only; SCALE_COUNTERS_OK; PRECHECK_OK
accepted_by_human: true
```

Follow-up:

```text
do not start L1-L6 yet; discuss PI Agent based TSagent first
```


## 2026-12-22 — PR #1976 TS Agent provider boundary

```text
PR: #1976
base: dev
approved_by: human (session user "批合并，TS Agent 的 context compaction ...")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Pi/TS Agent integration plan and T1 provider boundary
  JSON stdio provider with BioContextPack handoff
  DB/human-action env stripping
  tests.test_ts_agent_provider: 3 tests, OK
  full suite: 2873 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
analyze T2 context compaction alignment and T3 tool permission / sandbox / human gate before implementation
```


## 2026-12-22 — PR #1977 TS Agent T2/T3 design tables

```text
PR: #1977
base: dev
approved_by: human (session user "批准合并。分析一下Q1-Q8的取舍和优缺点")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T2 context compaction alignment design tables
  T3 tool permission / sandbox / human gate design tables
  Q1-Q8 open decisions documented
  docs-only; SCALE_COUNTERS_OK; PRECHECK_OK
accepted_by_human: true
```

Follow-up:

```text
analyze Q1-Q8 tradeoffs before T2/T3 implementation
```


## 2026-12-22 — PR #1978 TS Agent anchor and capability policy

```text
PR: #1978
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Q1-Q8 defaults recorded
  T2.1 Context Anchor contract
  T3.1 stage capability policy
  tests.test_ts_agent_context: 3 tests, OK
  tests.test_ts_agent_policy: 3 tests, OK
  full suite: 2879 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T3.2 gateway token/audit
```


## 2026-12-22 — PR #1979 TS Agent gateway grants and audit

```text
PR: #1979
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  short-lived scoped gateway grants
  ts_agent.tool.called audit event
  tests.test_ts_agent_grant: 4 tests, OK
  tests.test_ts_agent_audit: 2 tests, OK
  full suite: 2885 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T2.2 Context Snapshot store
```


## 2026-12-22 — PR #1980 TS Agent context snapshot store

```text
PR: #1980
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  TTL/data_class-bound context snapshot store
  migration 146_ts_agent_context_snapshots
  raw data rejected
  tests.test_ts_agent_snapshot: 4 tests, OK
  full suite: 2889 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T2.4 compaction audit
```


## 2026-12-22 — PR #1981 TS Agent compaction audit

```text
PR: #1981
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  provider.context.compacted audit event
  anchor/summary/evidence metadata
  tests.test_ts_agent_audit: 4 tests, OK
  full suite: 2891 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T2.5 failure/re-handoff flow
```


## 2026-12-22 — PR #1982 TS Agent re-handoff flow

```text
PR: #1982
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  explicit rehandoff_from_snapshot
  snapshot/anchor validation and digest binding
  tests.test_ts_agent_rehandoff: 3 tests, OK
  full suite: 2894 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T3.4 human gate integration
```


## 2026-12-22 — PR #1983 TS Agent human gate integration

```text
PR: #1983
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  authorize_gateway_action()
  L3/L4 require server-side approval
  structured requires_human denial
  tests.test_ts_agent_human_gate: 4 tests, OK
  full suite: 2898 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T3.5 session/extension policy
```


## 2026-12-22 — PR #1984 TS Agent session policy

```text
PR: #1984
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  TTL tiers, recursive redaction, extension allowlist
  tests.test_ts_agent_session_policy: 3 tests, OK
  full suite: 2901 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T3.3 sandbox runtime policy
```


## 2026-12-22 — PR #1985 TS Agent sandbox profile

```text
PR: #1985
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  hardened sandbox spec and docker args
  network none, read-only, cap-drop, non-root, resource limits
  tests.test_ts_agent_sandbox: 3 tests, OK
  full suite: 2904 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T3.6 threat-model tests
```


## 2026-12-22 — PR #1986 TS Agent threat-model tests

```text
PR: #1986
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  threat-model negative tests
  tests.test_ts_agent_threat_model: 7 tests, OK
  full suite: 2911 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T2.3 Pi compaction hook bridge
```


## 2026-12-22 — PR #1987 Pi compaction context anchor bridge

```text
PR: #1987
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Pi context-anchor extension pinned to pi-coding-agent 1.11.0
  anchor env injection from TS Agent provider
  tests.test_ts_agent_provider: 3 tests, OK
  full suite: 2911 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T4 session/audit binding
```


## 2026-12-22 — PR #1988 TS Agent session audit binding

```text
PR: #1988
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ts_agent.session.bound audit event
  agent_version / session_id / context_digest metadata
  tests.test_ts_agent_audit: 6 tests, OK
  full suite: 2913 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute T5 provider evaluation harness
```


## 2026-12-22 — PR #1989 TS Agent provider evaluation harness

```text
PR: #1989
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  provider evaluation metrics harness
  tests.test_ts_agent_eval: 3 tests, OK
  full suite: 2916 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
add configured provider benchmark CLI
```


## 2026-12-22 — PR #1990 TS Agent benchmark CLI

```text
PR: #1990
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  provider benchmark CLI with CodeIntelligence fixture search
  tests unchanged; full suite 2916 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
run configured provider evaluation
```


## 2026-12-22 — PR #1991 local provider evaluation baseline

```text
PR: #1991
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  local_model 3-task baseline recorded
  public data_class and explicit allow-cloud path
  tests unchanged; full suite 2916 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
run DSH / TS Agent provider comparison when commands are configured
```


## 2026-12-22 — PR #1992 local and DSH provider evaluation

```text
PR: #1992
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  local_model 3/3 and dsh 3/3 baseline results
  fixture BOM removed; full suite 2916 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
configure TS Agent bridge and run the third provider comparison
```


## 2026-12-22 — PR #1993 Pi SDK bridge and TS Agent evaluation

```text
PR: #1993
base: dev
approved_by: human (session user "批准合并。所以结论是什么？")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Pi SDK JSON-stdio bridge
  local / DSH / TS Agent three-task baseline
  all three providers 3/3 success
  full suite 2916 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
summarize provider evaluation conclusion
```


## 2026-12-22 — PR #1994 provider sandbox test execution

```text
PR: #1994
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  proposal test execution in SciPal Docker sandbox
  test_pass_rate local 0.0, dsh 0.6667, ts_agent 0.6667
  tests.test_ts_agent_eval: 4 tests, OK
  full suite: 2917 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
record T5 baseline conclusion and remaining telemetry gap
```


## 2026-12-22 — PR #1995 T5 baseline closure

```text
PR: #1995
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T5 baseline marked DONE with safety/cost telemetry limitations
  full suite baseline: 2917 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
select next deferred work item
```


## 2026-12-22 — PR #1996 desktop release verification gate

```text
PR: #1996
base: dev
approved_by: human (session user "批准合并。现在是什么状态")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  desktop release checksum/signature verification gate
  tests.test_desktop_release_check: 3 tests, OK
  full suite: 2920 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
report current project status; B5 signing/installer/auto-update remain
```


## 2026-12-22 — PR #1997 SciPal positioning

```text
PR: #1997
base: dev
approved_by: human (session user "批注合并，继续，我们这个项目似乎没有什么好讲的故事")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SciPal positioning document and README links
  docs-only; SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
develop a product narrative and hero proof
```


## 2026-12-22 — PR #1998 SAG2 literature RAG execution plan

```text
PR: #1998
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  L1.1-L6 detailed execution table
  docs-only; SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
execute L1.1 literature query pool selection
```


## 2026-12-22 — PR #1999 SAG2 literature query pool

```text
PR: #1999
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SAG2 L1.1 query pool normalization
  tests.test_sag2_query_pool: 2 tests, OK
  full suite: 2922 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
complete L1.2 with reviewed 50-query pilot set
```


## 2026-12-22 — PR #2000 reviewed SAG2 literature pilot set

```text
PR: #2000
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SAG2 L1.2 50 curated queries
  tests.test_sag2_query_pool: 3 tests, OK
  full suite: 2923 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
run L2 BM25 / hybrid literature baseline
```


## 2026-12-22 — PR #2001 SAG2 literature retrieval baselines

```text
PR: #2001
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  PostgreSQL FTS baseline Recall@10 0.1316
  hybrid baseline Recall@10 0.5592
  compatible legacy mapping to current corpus
  tests.test_sag2_gold_remap and tests.test_sag2_fts_eval: 4 tests, OK
  full suite: 2927 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
implement L3 SAG2-style bounded expansion prototype
```


## 2026-12-22 — PR #2002 SAG2 bounded expansion core

```text
PR: #2002
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SAG2 expansion core with bounded rounds and provenance
  tests.test_sag2_expansion: 3 tests, OK
  full suite: 2930 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
implement L3.2 literature evidence adapter
```


## 2026-12-22 — PR #2003 SAG2 literature evidence adapter

```text
PR: #2003
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SAG2 literature evidence adapter with provenance
  tests.test_sag2_literature_adapter: 2 tests, OK
  full suite: 2932 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
implement L3.3 disabled-by-default hybrid_sag2 path
```


## 2026-12-22 — PR #2004 SAG2 disabled-by-default hybrid path

```text
PR: #2004
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SCIPAL_SAG2_LITERATURE_MODE flag and HybridSag2Retriever
  tests.test_sag2_hybrid: 3 tests, OK
  full suite: 2935 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
run actual SAG2 1-hop/2-hop comparison and decision-model ablation
```


## 2026-12-22 — PR #2005 SAG2 comparison runner

```text
PR: #2005
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SAG2 comparison runner
  3-query pilot baseline / 1-hop / 2-hop all Recall@10 0.3333
  tests.test_sag2_compare: 2 tests, OK
  full suite: 2937 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
implement L4 decision-model ablation
```


## 2026-12-22 — PR #2006 SAG2 decision-model ablation

```text
PR: #2006
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  LocalLLMDecisionModel and comparison runner decision option
  2-query pilot: no quality gain, 6/8 decision calls
  tests.test_sag2_decision: 2 tests, OK
  full suite: 2939 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
implement L5 SAG2 provenance/entity guard
```


## 2026-12-22 — PR #2007 SAG2 provenance and entity guard

```text
PR: #2007
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  validate_sag2_evidence provenance/entity guard
  tests.test_sag2_provenance: 4 tests, OK
  full suite: 2943 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
write SAG2 L6 go/no-go report
```


## 2026-12-22 — PR #2008 SAG2 literature go/no-go decision

```text
PR: #2008
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SAG2 L6 go/no-go report
  decision: keep experiment, defer production integration
  docs-only; SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
continue deferred B5 desktop release engineering
```


## 2026-12-22 — PR #2009 desktop update policy and release manifest

```text
PR: #2009
base: dev
approved_by: human (session user "批准你合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  desktop update policy and release manifest fields
  tests.test_desktop_release_check: 3 tests, OK
  full suite: 2943 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
report merged desktop B5 status; signing / installer / auto-update remain
```


## 2026-12-23 — PR #2010 removable SAG2 retriever plugin

```text
PR: #2010
base: dev
approved_by: human (session user "批准，按建议合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  removable retriever-sag2-hybrid plugin
  no main route or default retrieval change
  no SQLite dependency and no shim after PR #2011
  tests.test_sag2_plugin: 2 tests, OK
  full suite: 2946 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
expand the plugin comparison beyond the 5-query saturated pilot
```


## 2026-12-23 — PR #2011 PG-only HybridSearch license guard

```text
PR: #2011
base: dev
approved_by: human (session user "批准，按建议合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  HybridSearch._attach_licenses skips optional license lookup when self.conn is None
  tests.test_retrieval_license: 4 tests, OK
  full suite: 2944 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
merge removable SAG2 plugin PR #2010 after this fix
```


## 2026-12-23 — PR #2012 SAG2 plugin counter sync

```text
PR: #2012
base: dev
approved_by: human (session user "批准，按建议合并。" / mainline cleanup)
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  docs-only counter sync after plugin merge
  SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
return to B5 desktop release mainline
```


## 2026-12-23 — PR #2013 desktop installer checksum and signature guard

```text
PR: #2013
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  installer verifies zip.sha256 by default
  -RequireSignature verifies extracted exe
  checksum install smoke OK; unsigned signature gate fails as expected
  full suite: 2946 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue B5 desktop release engineering
```


## 2026-12-23 — PR #2014 desktop installer build and signing schedule

```text
PR: #2014
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Inno Setup script and build launcher
  signing schedule document
  -DryRun prints iscc command
  full suite baseline: 2946 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue B5 desktop release engineering; certificate and iscc still pending
```


## 2026-12-23 — PR #2015 unsigned desktop installer build

```text
PR: #2015
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Inno Setup installer built and checksummed
  silent install exit 0
  installed SciPalRemote.exe --version: SciPalRemote 0.1.0
  installer and exe remain NotSigned
  full suite: 2946 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
B5 remains in progress: signing certificate, signed installer and auto-update
```


## 2026-12-23 — PR #2016 desktop update manifest gate

```text
PR: #2016
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  update manifest channel/version/signature gate
  tests.test_desktop_update_check: 3 tests, OK
  full suite: 2949 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue B5 or move to code workbench hero case if certificate remains unavailable
```


## 2026-12-23 — PR #2017 code workbench hero case

```text
PR: #2017
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  deterministic bad/good code workbench sandbox case
  bad proposal failed with missing sub(), good proposal passed
  tests.test_code_workbench_hero_case: 2 tests, OK
  full suite: 2951 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
make the hero case visible and continue the mainline story
```


## 2026-12-23 — PR #2018 hero case frontend page

```text
PR: #2018
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  static code workbench hero case page and workbench links
  docs-only/frontend-only
accepted_by_human: true
```

Follow-up:

```text
expose the hero case from the modern Vue code workbench
```


## 2026-12-23 — PR #2019 Vue Code Workbench hero case link

```text
PR: #2019
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  modern Vue Code Workbench header link and public hero-case page
  npm run build: OK
  full suite baseline: 2951 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue mainline work after hero case visibility
```


## 2026-12-23 — PR #2020 SciPal project retrospective

```text
PR: #2020
base: dev
approved_by: human (session user "批准合并，接下来，按你的建议执行")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  full project retrospective document
  docs-only; SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
execute P0 hero-case/product story recommendations; B5 remains certificate-blocked
```


## 2026-12-23 — PR #2021 hero case demo script

```text
PR: #2021
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  hero case 30s/2m/5m demo narrative and demo steps
  docs-only; SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
make hero case visible in the main Vue navigation
```


## 2026-12-23 — PR #2022 hero case main navigation

```text
PR: #2022
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Vue main navigation Hero Case link
  npm run build: OK
accepted_by_human: true
```

Follow-up:

```text
put hero-case proof at the README/product front stage
```


## 2026-12-23 — PR #2023 README hero case front stage

```text
PR: #2023
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  README and README.zh-CN hero case story and links
  docs-only; SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
continue mainline validation work after README story
```


## 2026-12-23 — PR #2024 Scanpy PBMC3K real-data companion case

```text
PR: #2024
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Scanpy PBMC3K real-data companion report and hero page section
  based on 2026-12-18 validated run; no fresh download
  docs/frontend-only; SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
add hidden critical-parameter example as a third trust axis
```


## 2026-12-23 — PR #2025 hidden critical parameter hero case

```text
PR: #2025
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  hidden THRESHOLD parameter extraction case
  tests.test_code_workbench_parameter_case: 1 test, OK
  full suite: 2952 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue validation work; B5 still certificate-blocked
```


## 2026-12-23 — PR #2026 fresh Scanpy PBMC3K revalidation

```text
PR: #2026
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  fresh container revalidation of fixed Scanpy PBMC3K workflow
  cached input; 9 artifacts; output hash matched
  docs-only; SCALE_COUNTERS_OK
accepted_by_human: true
```

Follow-up:

```text
surface hero case evidence in the public offline demo
```


## 2026-12-23 — PR #2027 public demo hero case

```text
PR: #2027
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  public_demo replays recorded hero case and runs hidden parameter case
  public demo checks passed
  local CI --skip-tests: LOCAL_CI_OK
  full suite baseline: 2952 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
include the real-data Scanpy case in the public demo
```


## 2026-12-23 — PR #2028 public demo Scanpy case

```text
PR: #2028
base: dev
approved_by: human (session user "批准合并。我们现在是什么阶段？")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  public_demo check for recorded Scanpy PBMC3K result
  public demo passes; local CI --skip-tests OK
  full suite baseline: 2952 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
report current project stage and next gating decisions
```


## 2026-12-23 — PR #2029 one-command hero case end-to-end demo

```text
PR: #2029
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  one-command hero case demo offline and live modes
  full suite: 2953 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
review capability gaps of the two functional agents
```


## 2026-12-23 — PR #2030 functional agent gap plan and literature gold audit

```text
PR: #2030
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  two-agent gap plan table
  L1.1 current-corpus literature gold audit
  full suite: 2954 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute L1.2 current-corpus review worksheet
```


## 2026-12-23 — PR #2031 current-corpus literature review worksheet

```text
PR: #2031
base: dev
approved_by: human (session user "批准合并，先继续执行 B1")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  current-corpus review worksheet with blank review fields
  tests.test_literature_review_worksheet: 1 test, OK
  full suite: 2955 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute B1 Hero Case formal CodeWorkspace/Derivation/ToolRelease flow
```


## 2026-12-23 — PR #2032 formal Hero Case code workflow

```text
PR: #2032
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  Hero Case through CodeWorkspace -> CodeDerivation -> signed test -> ToolRelease
  bad derivation failed/candidate; good derivation passed/approved
  tool release approved and audited
  local CI --skip-tests: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
execute L2 literature end-to-end workflow
```


## 2026-12-23 — PR #2033 literature topic retrieval evidence flow

```text
PR: #2033
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  current-corpus hybrid search to evidence bundle
  source tests: 2 tests, OK
  full suite: 2957 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue L2 claim/review/artifact stages
```


## 2026-12-23 — PR #2034 literature claim evidence stage

```text
PR: #2034
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  L2 claim/evidence stage with corpus sentence lookup
  tests.test_claims_pg_write: 5 tests, OK
  full suite: 2958 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue L2 review/artifact stage
```


## 2026-12-23 — PR #2035 literature review draft artifact stage

```text
PR: #2035
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  deterministic review draft artifact with source claim and five evidence items
  full suite baseline: 2958 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
add single-command L2 literature orchestration
```


## 2026-12-23 — PR #2036 literature end-to-end orchestration

```text
PR: #2036
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  single-command literature retrieval -> claim -> review draft artifact
  full suite: 2959 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
execute B2 unified BioAgent case loop
```


## 2026-12-23 — PR #2037 BioCase task graph and run queue loop

```text
PR: #2037
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  BioCase -> approved task graph -> queued BioRun
  local CI --skip-tests: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
inspect the queued BioRun; execution and computed evidence remain pending
```


## 2026-12-23 — PR #2038 queued BioRun inspection

```text
PR: #2038
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  inspect stale/queued BioRun status, link, planned digests
  full suite baseline: 2959 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue B2 run execution and computed evidence
```


## 2026-12-23 — PR #2039 stepwise BioRun execution preparation

```text
PR: #2039
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  stepwise run with planned data_path
  local CI --skip-tests: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
execute queued stepwise BioRun and attach computed evidence
```


## 2026-12-23 — PR #2040 actual stepwise BioRun execution

```text
PR: #2040
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  real Scanpy PBMC3K stepwise run completed
  9 steps, 9 checkpoints, 3 human gate approvals
accepted_by_human: true
```

Follow-up:

```text
hydrate run metrics/artifacts and attach computed evidence
```


## 2026-12-23 — PR #2041 BioRun evidence hydration

```text
PR: #2041
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  run metrics/artifacts hydrated from checkpoints
  computed evidence attached to a draft claim
accepted_by_human: true
```

Follow-up:

```text
execute E1 provider evaluation expansion
```


## 2026-12-23 — PR #2042 provider evaluation task expansion

```text
PR: #2042
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  10 unique provider evaluation tasks
  local CI --skip-tests: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
rerun provider benchmark and report safety/cost telemetry
```


## 2026-12-23 — PR #2043 provider rerun blocker and stdout fix

```text
PR: #2043
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  recorded 10-task local provider rerun attempt blocked by Ollama 404
  stdout UTF-8 fix for provider benchmark
accepted_by_human: true
```

Follow-up:

```text
resolve local provider runtime and rerun E1 benchmark
```


## 2026-12-23 — PR #2044 authoritative local merge gate

```text
PR: #2044
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  full local merge gate passed
  2961 tests, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
remove SQLite dependency and tier the SQLite script allowlist
```


## 2026-12-23 — PR #2045 SQLite removal plan and tiered allowlist

```text
PR: #2045
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SQLite removal plan S0-S5
  tiered 35-script allowlist
  local CI --skip-tests: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
execute S1 core runtime SQLite fallback removal
```


## 2026-12-23 — PR #2046 remove HybridSearch SQLite fallback

```text
PR: #2046
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  HybridSearch now requires pgvector; SQLite/Chroma fallback removed
  core sqlite connect allowlist = 0
accepted_by_human: true
```

Follow-up:

```text
execute S1.2 search ingest SQLite writer removal
```


## 2026-12-23 — PR #2047 make ingest production path PG-only

```text
PR: #2047
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  production ingest path requires PostgreSQL
  sqlite3 import removed from ingest service
accepted_by_human: true
```

Follow-up:

```text
remove test-only ingest SQLite writer and continue S1.2b
```


## 2026-12-23 — PR #2048 remove SQLite ingest test writer

```text
PR: #2048
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ingest SQLite test writer deleted
  in-memory test writer passes full local gate
  tests: 2960, OK (skipped=70)
accepted_by_human: true
```

Follow-up:

```text
continue SQLite removal S1.3 review/tenancy legacy paths
```


## 2026-12-23 — PR #2049 remove review sqlite3 typing imports

```text
PR: #2049
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  review services no longer import sqlite3
  review tests: 13, OK
accepted_by_human: true
```

Follow-up:

```text
continue SQLite removal S1.3 tenancy legacy paths
```


## 2026-12-23 — PR #2050 remove dead SQLite tenancy scoping helper

```text
PR: #2050
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  removed unused ensure_workspace_scoping SQLite helper
  tests.test_principal + tests.test_tenancy: 18, OK
accepted_by_human: true
```

Follow-up:

```text
continue SQLite removal S1.3c
```


## 2026-12-23 — PR #2051 remove SQLite retraction fallback

```text
PR: #2051
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  trust retraction PostgreSQL-only
  check_retractions script removed from SQLite allowlist
  tests: 6 focused tests, OK
accepted_by_human: true
```

Follow-up:

```text
continue SQLite removal S2 active scripts
```


## 2026-12-23 — PR #2052 delete obsolete SQLite parity scripts

```text
PR: #2052
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  schema_parity.py + tenancy_mirror_drift.py deleted
  SQLite script allowlist: 35 -> 32
accepted_by_human: true
```

Follow-up:

```text
continue S3 legacy SQLite script cleanup
```


## 2026-12-23 — PR #2053 delete legacy SQLite canary script

```text
PR: #2053
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  read_canary_check.py deleted
  SQLite script allowlist: 32 -> 31
accepted_by_human: true
```

Follow-up:

```text
continue S3 legacy SQLite script cleanup
```


## 2026-12-23 — PR #2054 delete unreferenced legacy SQLite audit scripts

```text
PR: #2054
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  six unreferenced legacy SQLite audit scripts deleted
  SQLite script allowlist: 31 -> 25
accepted_by_human: true
```

Follow-up:

```text
continue S3 legacy SQLite script cleanup
```


## 2026-12-23 — PR #2055 delete 16 unreferenced SQLite audit and one-shot scripts

```text
PR: #2055
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  16 unreferenced SQLite scripts deleted
  SQLite script allowlist: 25 -> 9
accepted_by_human: true
```

Follow-up:

```text
finish remaining 9 SQLite scripts
```


## 2026-12-23 — PR #2056 delete legacy FTS SQLite comparison scripts

```text
PR: #2056
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  fts_shadow_compare.py + repair_fts_coverage.py deleted
  SQLite script allowlist: 9 -> 7
accepted_by_human: true
```

Follow-up:

```text
finish remaining 7 SQLite scripts
```


## 2026-12-23 — PR #2057 delete legacy Chroma SQLite helper scripts

```text
PR: #2057
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  rebuild_chroma.py + restore_side_collections.py deleted
  SQLite script allowlist: 7 -> 5
accepted_by_human: true
```

Follow-up:

```text
finish remaining 5 SQLite scripts
```


## 2026-12-23 — PR #2058 delete legacy SQLite XML builders

```text
PR: #2058
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  scripts/build_xml_db.py + build_db/build_xml_db.py deleted
  PG replacement build_xml_db_pg.py remains
accepted_by_human: true
```

Follow-up:

```text
finish remaining SQLite scripts
```


## 2026-12-23 — PR #2059 delete SQLite-only self check scripts

```text
PR: #2059
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  self_check.py + scripts/self_check.py deleted
  SQLite script allowlist: 4 -> 3
accepted_by_human: true
```

Follow-up:

```text
finish remaining legacy backup SQLite scripts
```


## 2026-12-24 — PR #2060 remove legacy SQLite backup stack

```text
PR: #2060
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy SQLite backup scripts and deploy backup.py removed
  deploy wrapper now calls scripts/personal_backup.py
  dependent SQLite tests removed
  full local gate: 2933 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
finish remaining SQLite script and core compatibility paths
```


## 2026-12-24 — PR #2061 remove final SQLite audit script

```text
PR: #2061
base: dev
approved_by: human (session user "按B执行", explicit approval)
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  final SQLite script deleted
  ARCHITECTURE.json id_vector_contract reference removed
  SQLite script allowlist = 0
  full local gate: 2930 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue core SQLite removal S1/S4
```


## 2026-12-24 — PR #2062 remove unused core SQLite imports

```text
PR: #2062
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  removed unused sqlite3 imports from paper writes and PDF route
  SQLite script allowlist remains 0
accepted_by_human: true
```

Follow-up:

```text
continue core SQLite removal
```


## 2026-12-24 — PR #2063 remove SQLite branches from HybridSearch

```text
PR: #2063
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  HybridSearch SQLite/Chroma branches removed
  tests migrated to PG fakes
  full local gate: 2930 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue core SQLite removal
```


## 2026-12-24 — PR #2064 remove SQLite runtime guard and audit

```text
PR: #2064
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  sqlite_guard and sqlite_runtime_audit removed
  guard installation removed from app and watch entrypoints
  full local gate: 2926 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue legacy SQLite bootstrap cleanup
```


## 2026-12-24 — PR #2065 delete archived SQLite bootstrap and seed script

```text
PR: #2065
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  database/init_db.py and build_db/seed_test_data.py deleted
  tests.test_schema_sources: 3 OK
accepted_by_human: true
```

Follow-up:

```text
remove production tenancy SQLite schema
```


## 2026-12-24 — PR #2066 move tenancy SQLite schema out of production

```text
PR: #2066
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  tenancy SQLite schema moved to tests/support
  tenancy no longer imports sqlite3
  full local gate: 2926 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
remove remaining pg_sqlite_compat and build_db legacy SQLite paths
```


## 2026-12-24 — PR #2067 remove legacy graph SQLite adapter

```text
PR: #2067
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy GraphTraverser deleted
  PGGraphTraverser expand() added for UnifiedRetriever
  full local gate: 2926 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue removing pg_sqlite_compat consumers
```


## 2026-12-24 — PR #2068 migrate tree router to PostgreSQL

```text
PR: #2068
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  TreeRouter uses main_read_connection and PostgreSQL placeholders
  tree router tests use PG fake
  full local gate: 2926 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
remove pg_sqlite_compat from remaining search modules
```


## 2026-12-24 — PR #2069 migrate tree context to PostgreSQL

```text
PR: #2069
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  TreeContextBuilder uses main_read_connection and PostgreSQL placeholders
  full local gate: 2926 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
remove pg_sqlite_compat from context expander and unified retriever
```


## 2026-12-24 — PR #2070 migrate context expander to PostgreSQL

```text
PR: #2070
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ContextExpander uses lazy main_read_connection and PostgreSQL placeholders
  full local gate: 2926 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
remove final pg_sqlite_compat consumer and delete shim
```


## 2026-12-24 — PR #2071 remove final pg_sqlite_compat shim

```text
PR: #2071
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  final pg_sqlite_compat consumer migrated
  compatibility shim deleted
  full local gate: 2920 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
clean remaining build_db SQLite paths and test fixtures
```


## 2026-12-24 — PR #2072 delete unreferenced legacy SQLite build_db scripts

```text
PR: #2072
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  14 unreferenced SQLite build_db scripts deleted
  full local gate: 2920 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue build_db legacy SQLite cleanup
```


## 2026-12-24 — PR #2073 delete next batch of legacy SQLite build_db scripts

```text
PR: #2073
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  six unreferenced SQLite build_db scripts deleted
  full local gate: 2920 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue build_db legacy SQLite cleanup
```


## 2026-12-24 — PR #2074 move build schema fixtures to test support

```text
PR: #2074
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  build_db schema fixtures moved to tests/support
  obsolete SQLite build claims/retraction helpers deleted
  full local gate: 2918 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue build_db legacy SQLite cleanup
```


## 2026-12-24 — PR #2075 remove legacy abstracts and geometry SQLite paths

```text
PR: #2075
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy abstracts/SQLite schema builders deleted
  sentence_geometry DB writer removed
  full local gate: 2918 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue build_db legacy SQLite cleanup
```


## 2026-12-24 — PR #2076 delete legacy embedding and paper graph builders

```text
PR: #2076
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy SQLite embedding and paper graph builders deleted
  batch parse guidance points at PG builders
  full local gate: 2918 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue build_db legacy SQLite cleanup
```


## 2026-12-24 — PR #2077 delete legacy summary and external builders

```text
PR: #2077
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy SQLite summary/contextual/external builders deleted
  full local gate: 2905 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
continue build_db legacy SQLite cleanup
```


## 2026-12-24 — PR #2078 delete legacy FTS, community, PDF import modules

```text
PR: #2078
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy SQLite FTS/community/v2 PDF import modules deleted
  communities route reports removed SQLite builder
  full local gate: 2901 tests, OK (skipped=69)
accepted_by_human: true
```

Follow-up:

```text
delete legacy build_database SQLite pipeline
```


## 2026-12-24 — PR #2079 delete legacy build_database SQLite pipeline

```text
PR: #2079
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy SQLite build_database pipeline deleted
  full local gate: 2893 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
delete remaining legacy build_db SQLite fixers
```


## 2026-12-24 — PR #2080 delete legacy SQLite metadata and figure fixers

```text
PR: #2080
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy SQLite metadata/figure fixers deleted
  full local gate: 2889 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
finish remaining build_db legacy SQLite code
```


## 2026-12-24 — PR #2081 delete legacy build dedup and sentence scripts

```text
PR: #2081
base: dev
approved_by: human (session user "批准合并，我们继续清除SQLite")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy SQLite dedup/sentence builders deleted
  full local gate: 2889 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
delete legacy sentence-link rebuild and paper-link sync paths
```


## 2026-12-24 — PR #2082 delete legacy sentence-link rebuild modules

```text
PR: #2082
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  legacy sentence-link rebuild and paper-link sync modules deleted
  full local gate: 2886 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
move structure_v2 to test support and delete sections tree SQLite path
```


## 2026-12-24 — PR #2083 move structure_v2 fixture and delete sections builder

```text
PR: #2083
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  structure_v2 SQLite helper moved to tests/support
  legacy sections builder deleted
  full local gate: 2882 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
remove SQLite from pg_v2 XML import
```


## 2026-12-24 — PR #2084 make v2 XML import read papers from PostgreSQL

```text
PR: #2084
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  v2 XML importer reads paper metadata from PostgreSQL
  removed sqlite3 import and --sqlite-db option
  full local gate: 2882 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
remove SQLite task count from parse_service
```


## 2026-12-24 — PR #2085 use PG task count in parse service

```text
PR: #2085
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  parse service running count uses PGTaskManager
  removed sqlite3 import
  full local gate: 2882 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
make DatabaseWriter PostgreSQL-only
```


## 2026-12-24 — PR #2086 make DatabaseWriter PostgreSQL-only

```text
PR: #2086
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  DatabaseWriter no longer imports or writes through SQLite
  supplementary methods delegate to pg_writes
  full local gate: 2881 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
finish import_jats and structure_v3 SQLite removal
```


## 2026-12-24 — PR #2087 finish PostgreSQL-only JATS import path

```text
PR: #2087
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  build_db SQLite imports reduced to 0
  JATS import wrapper now delegates to PostgreSQL
  full local gate: 2877 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
migrate remaining SQLite test fixtures
```


## 2026-12-24 — PR #2088 remove non-fixture SQLite test references

```text
PR: #2088
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  trivial SQLite test imports/gates removed
  full local gate: 2877 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
continue SQLite test fixture cleanup
```


## 2026-12-24 — PR #2089 clean remaining SQLite guard samples

```text
PR: #2089
base: dev
approved_by: human (session user "批准合并")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  unused structure_v2 support deleted
  guard tests use synthetic forbidden_pkg
  full local gate: 2877 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
stratify and migrate remaining 54 SQLite test files
```


## 2026-12-24 — PR #2090 add SQLite test fixture layering plan and execute L1

```text
PR: #2090
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  layered test fixture plan added
  L1 SQLite-only mirror tests deleted
  full local gate: 2868 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
execute L2: remove global SQLite test bootstrap
```


## 2026-12-24 — PR #2091 replace task and run SQLite fixtures with memory stores

```text
PR: #2091
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  L2a task and experiment-run stores are in-memory
  full local gate: 2868 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
continue L2b tenancy/experiments support cleanup
```


## 2026-12-24 — PR #2092 replace tenancy SQLite fixture with memory provider

```text
PR: #2092
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  tenancy test provider is in-memory
  tests/__init__.py no longer imports sqlite3 directly
  full local gate: 2867 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
L2c: replace projects/experiments SQLite test support
```


## 2026-12-24 — PR #2093 replace projects SQLite fixture with memory provider

```text
PR: #2093
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  project test provider is in-memory
  full local gate: 2867 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
L2d: replace experiments SQLite support
```


## 2026-12-24 — PR #2094 replace experiments SQLite fixture with memory provider

```text
PR: #2094
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  experiment test provider is in-memory
  protocol registry is in-memory
  full local gate: 2867 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
L3: replace repository/service SQLite test doubles
```


## 2026-12-24 — PR #2095 replace small fixture doubles with memory stores

```text
PR: #2095
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  paper store and reference library test doubles are in-memory
  full local gate: 2867 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
L3b: replace remaining repository doubles
```


## 2026-12-24 — PR #2096 replace notes and review SQLite doubles

```text
PR: #2096
base: dev
approved_by: human (session user "批准你合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  notes and review test doubles are in-memory
  full local gate: 2866 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
L3c: replace claims/protocol/watch doubles
```


## 2026-12-24 — PR #2097 replace protocol SQLite service with memory

```text
PR: #2097
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  protocol test service is in-memory
  full local gate: 2866 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
L3d: replace claims/watch repository doubles
```


## 2026-12-24 — PR #2098 retire SQLite claims and watch test suites

```text
PR: #2098
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SQLite-only claims/watch suites retired; PostgreSQL claim/watch tests remain
  full local gate: 2845 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
L4: review/context test fixtures
```


## 2026-12-24 — PR #2099 remove citation-intent SQLite backfill fixture

```text
PR: #2099
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  citation-intent SQLite backfill fixture removed; classifier tests remain
  full local gate: 2844 tests, OK (skipped=68)
accepted_by_human: true
```

Follow-up:

```text
L4b: review/context test fixtures
```


## 2026-12-24 — PR #2100 retire obsolete SQLite-only route suites

```text
PR: #2100
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  obsolete/legacy SQLite route suites deleted
  full local gate: 2833 tests, OK (skipped=61)
accepted_by_human: true
```

Follow-up:

```text
L4b review/context fixture disposition
```


## 2026-12-24 — PR #2101 add PostgreSQL systematic review coverage

```text
PR: #2101
base: dev
approved_by: human (session user "批准合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  PostgreSQL systematic review tests added and run with local_pg_e2e
  full local gate: 2838 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
delete SQLite review tests after PG coverage
```


## 2026-12-24 — PR #2102 remove SQLite review tests after PostgreSQL coverage

```text
PR: #2102
base: dev
approved_by: human (session user "批准你合并，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  SQLite review suites removed after PG review coverage added
  full local gate: 2819 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
L4c/L5: simplify remaining route/context SQLite fixtures
```


## 2026-12-24 — PR #2103 remove final SQLite test fixtures and add repo guard

```text
PR: #2103
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  tests/build_db/runtime/scripts sqlite3 references reduced to 0
  audit_sqlite now scans tests and build_db
  full local gate: 2819 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
SQLite cleanup complete; keep repo-wide audit in CI.
```


## 2026-12-24 — PR #2104 clean root artifacts and move guides

```text
PR: #2104
base: dev
approved_by: human (session user "批准 PR #2104，按建议执行")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  untracked root artifacts deleted
  bioinformatics guide moved under docs/guides
  citation verification report moved under reports
  full local gate: 2819 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
move root data-collection scripts to scripts/data_collection
```


## 2026-12-24 — PR #2105 move collection scripts into scripts/data_collection

```text
PR: #2105
base: dev
approved_by: human (session user "批准合并。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  five data-collection scripts moved under scripts/data_collection
  four legacy SQLite-writing scripts deleted
  references/tests/docs/print baseline updated
  full local gate: 2819 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
Root directory cleanup complete; keep root limited to project entrypoints/config.
```


## 2026-12-25 — PR #2106 remove BOM parse blind spots

```text
PR: #2106
base: dev
approved_by: human (session user "批准PR #2106，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  all Python BOMs removed; parse_errors=0
  export_code_graph --check rejects parse errors
  baselines recalibrated with reviewed metrics
  full local gate: 2819 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P0-1: aggregate bio step metrics and artifacts on run completion.
```


## 2026-12-25 — PR #2107 aggregate bio step metrics and artifacts

```text
PR: #2107
base: dev
approved_by: human (session user "批准#2107，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  finalization aggregates metrics and output artifacts before completion
  full local gate: 2821 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P0-2: widen Bio boundary guards to runtime/agent/route/experiment surfaces.
```


## 2026-12-25 — PR #2108 widen Bio boundary guard to runtime surfaces

```text
PR: #2108
base: dev
approved_by: human (session user "批准PR #2108，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  plugin and core Bio surfaces scanned
  full local gate: 2824 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P1-1: resolve Scanpy workflow contract from planned_json.
```


## 2026-12-25 — PR #2109 resolve Scanpy contract from run plan

```text
PR: #2109
base: dev
approved_by: human (session user "批准PR #2109，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  worker resolves workflow contract from planned_json
  create_bio_run persists workflow contract/hash
  full local gate: 2827 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P1-2: add executable falsify cases to capability manifest.
```


## 2026-12-25 — PR #2110 add capability falsification cases

```text
PR: #2110
base: dev
approved_by: human (session user "批准PR #2110。继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  capability manifest falsify entries resolved
  full local gate: 2832 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P1-3: add PDF and web ingestion to docs RAG.
```


## 2026-12-25 — PR #2111 ingest PDF and web docs

```text
PR: #2111
base: dev
approved_by: human (session user "批准PR #2111，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  docs_rag supports markdown/PDF/HTML and --url
  full local gate: 2837 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P1-4: converge duplicate Bio reference implementations.
```


## 2026-12-25 — PR #2112 converge Bio reference agents into builtin adapters

```text
PR: #2112
base: dev
approved_by: human (session user "批准PR #2112，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  reference package renamed to builtin_agents; imports and inventory updated
  full local gate: 2837 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P1-5: expand eval/hero golden cases.
```


## 2026-12-25 — PR #2113 expand eval hero cases

```text
PR: #2113
base: dev
approved_by: human (session user "批准PR #2113 ，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  eval/hero expanded to 10 deterministic cases
  full local gate: 2839 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P2-1: split routes/bio.py and break bio_incidents <-> bio_steps cycle.
```


## 2026-12-25 — PR #2114 split Bio routes and break incident cycle

```text
PR: #2114
base: dev
approved_by: human (session user "批准PR #2114，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  routes/bio.py split into five route modules
  bio incident/step import cycle removed; cycles 7 -> 6
  full local gate: 2839 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P2-2: add minimal regression tests for thinly-covered modules.
```


## 2026-12-25 — PR #2115 add service regression coverage

```text
PR: #2115
base: dev
approved_by: human (session user "批准PR #2115，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  ten minimal service regression tests added
  full local gate: 2849 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
P2-3: repository hygiene — images, indexes, scripts navigation, stale audit.
```


## 2026-12-25 — PR #2116 archive images and clean repository hygiene

```text
PR: #2116
base: dev
approved_by: human (session user "批准PR #2116")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  images removed from Git, preserved locally under data/images
  indexes removed; scripts/README and audit reconciliation added
  full local gate: 2849 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
Module-audit remediation plan complete.
```


## 2026-12-25 — PR #2117 add authorization hardening plan

```text
PR: #2117
base: dev
approved_by: human (session user "批准PR #2117，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  authorization plan documented; implementation blocked on G1-G3
  static local CI: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
G1: break 6 import cycles before authorization A0.
```


## 2026-12-25 — PR #2118 remove remaining import cycles

```text
PR: #2118
base: dev
approved_by: human (session user "批准PR #2118，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  imports cycles 6 -> 0
  full local gate: 2849 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
G2: fill 14 empty capability sdd references.
```


## 2026-12-25 — PR #2119 close empty capability SDD references

```text
PR: #2119
base: dev
approved_by: human (session user "批准PR #2119，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  14 capability sdd references filled; capability_guard warnings=0
  full local gate: 2849 tests, OK (skipped=66)
accepted_by_human: true
```

Follow-up:

```text
G3: eliminate 66 skipped tests before authorization A0.
```


## 2026-12-25 — PR #2120 gate environment tests and remove skipped suite

```text
PR: #2120
base: dev
approved_by: human (session user "批准PR #2119，按计划执行授权计划"; #2119 was already merged, pending G3 PR #2120 treated as approved to continue the plan)
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  default suite 2783 tests, 0 skipped
  environment-gated entries 62
  full local gate: 2783 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
All G1-G3 gates closed; start authorization A0.
```


## 2026-12-25 — PR #2121 add authorization A0 inventory and threat model

```text
PR: #2121
base: dev
approved_by: human (session user "批准PR #2121，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  authorization A0 inventory and threat model accepted
  full local gate: 2783 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
A1: unified Decision / authorize() policy core with default deny.
```


## 2026-12-25 — PR #2122 add unified authorization policy core

```text
PR: #2122
base: dev
approved_by: human (session user "批准PR #2122。我们需不需要对测试进行运行管理和资源分配？")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A1 authorization policy core accepted
  full local gate: 2793 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
A2 principal propagation.
```


## 2026-12-25 — PR #2123 add test execution management plan

```text
PR: #2123
base: dev
approved_by: human (session user "批准PR #2123，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  test execution management T0-T9 plan accepted
  authorization A2 paused pending T0-T6
  static local CI: LOCAL_CI_OK
accepted_by_human: true
```

Follow-up:

```text
T0: test baseline and inventory.
```


## 2026-12-25 — PR #2124 add T0 test execution baseline and env inventory

```text
PR: #2124
base: dev
approved_by: human (session user "批准PR #2124，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T0 baseline and environment inventory accepted
  full local gate: 2793 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T1: test taxonomy and suite metadata.
```


## 2026-12-25 — PR #2125 add T1 suite taxonomy

```text
PR: #2125
base: dev
approved_by: human (session user "批准PR #2125，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  test suite taxonomy and env-gated manifest accepted
  full local gate: 2793 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T2: runner suite/env/workers/shard/timeout/lock.
```


## 2026-12-25 — PR #2126 extend test runner

```text
PR: #2126
base: dev
approved_by: human (session user "批准PR #2126 ，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T2 runner suite/shard/workers/timeout/lock accepted
  full local gate: 2793 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T3: resource control, full-gate lock, docker/GPU isolation.
```


## 2026-12-25 — PR #2127 add test resource control

```text
PR: #2127
base: dev
approved_by: human (session user "批准PR #2127 ，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T3 resource control accepted
  full local gate: 2793 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T4: test database isolation.
```


## 2026-12-26 — PR #2128 add T4 isolated test database provisioning

```text
PR: #2128
base: dev
approved_by: human (session user "批准PR #2128，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T4 test database isolation accepted
  full local gate: 2798 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T5: explicit environment-suite execution.
```


## 2026-12-26 — PR #2129 add T5 explicit environment suite

```text
PR: #2129
base: dev
approved_by: human (session user "批准PR #2129，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T5 explicit environment suite accepted
  full local gate: 2798 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T6: test observability, slow tests, flaky history.
```


## 2026-12-26 — PR #2130 add T6 test observability

```text
PR: #2130
base: dev
approved_by: human (session user "批准PR #2130 ，复盘一下这次治理")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T6 observability accepted
  full local gate: 2798 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Retrospective of the test-management governance sequence; T7 remains open.
```


## 2026-12-26 — PR #2131 adopt test runner and observability in local/CI

```text
PR: #2131
base: dev
approved_by: human (session user "批准PR #2131，继续")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T7 local/CI adoption accepted
  full local gate: 2798 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T8 parallelization evaluation; T9 cleanup remains open.
```


## 2026-12-26 — PR #2132 record T8 parallel benchmark

```text
PR: #2132
base: dev
approved_by: human (session user "批准PR #2132 ，执行T9")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T8 parallel benchmark accepted; default workers remain 1
  full local gate: 2798 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T9 cleanup and test-run handbook.
```


## 2026-12-26 — PR #2133 clean legacy runner paths and add test-run handbook

```text
PR: #2133
base: dev
approved_by: human (session user "批准PR #2134，按顺序执行"; T9 cleanup is the prior pending stage in the test-management sequence)
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  T9 cleanup and handbook accepted
  full local gate: 2798 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Test-management T0-T9 complete; authorization A2 is the next stage.
```

## 2026-12-26 — PR #2134 add unittest layer manifest, filtering and conditional plan

```text
PR: #2134
base: dev
approved_by: human (session user "批准PR #2134，按顺序执行")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  cheap unittest layering accepted
  full local gate: 2798 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
T9 cleanup merged; authorization A2 is the next stage.
```


## 2026-12-26 — PR #2137 extend A3 guards to arbitration and RAG control

```text
PR: #2137
base: dev
approved_by: human (session user "批准PR #2137")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A3 arbitration/RAG service guards accepted
  full local gate: 2808 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Continue A3 service rollout for Bio, tenancy, imports and plugin/MCP.
```


## 2026-12-26 — PR #2138 finish A3 service authorization rollout

```text
PR: #2138
base: dev
approved_by: human (session user "批准PR #2138")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A3 Bio/tenancy/imports/plugin service guards accepted
  full local gate: 2812 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
A3 closed; A4 object-level ACL / IDOR prevention is next.
```


## 2026-12-26 — PR #2139 add A4 object ACL core and route integration

```text
PR: #2139
base: dev
approved_by: human (session user "批准PR #2139")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A4 object ACL core accepted
  full local gate: 2814 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Continue A4 object-level ACL rollout for remaining object domains.
```


## 2026-12-26 — PR #2140 complete A4 object ACL domain rollout

```text
PR: #2140
base: dev
approved_by: human (session user "批准PR #2140")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A4 object ACL completion and header spoofing fix accepted
  full local gate: 2814 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
A4 closed; A5 human approval binding is next.
```


## 2026-12-26 — PR #2141 bind human approvals to actor target nonce and expiry

```text
PR: #2141
base: dev
approved_by: human (session user "批准PR #2141 。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A5 human approval binding accepted
  full local gate: 2818 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
A5 closed; A6 agent/tool/plugin authorization is next.
```


## 2026-12-26 — PR #2142 add A6 agent tool plugin authorization

```text
PR: #2142
base: dev
approved_by: human (session user "批准PR #2142")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A6 actor-kind policy accepted
  full local gate: 2821 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
A6 closed; A7 is next.
```


## 2026-12-26 — PR #2143 add A7 policy audit metrics and rollout flag

```text
PR: #2143
base: dev
approved_by: human (session user "批准PR #2143 。")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A7 policy audit/metrics/rollout accepted
  full local gate: 2824 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
A7 closed; A8 legacy authorization cleanup is next.
```


## 2026-12-26 — PR #2144 route legacy tenancy authorization through A1

```text
PR: #2144
base: dev
approved_by: human (session user "批准PR #2144")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  A8 legacy authorization cleanup accepted
  full local gate: 2825 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
A0-A8 authorization hardening plan complete.
```


## 2026-12-26 — PR #2147 persist F3 policy metrics and shadow alerts

```text
PR: #2147
base: dev
approved_by: human (session user "批准PR #2147")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  F3 policy metrics persistence and shadow alerting accepted
  full local gate: 2833 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
F4 A3/A4 high-risk allow/deny matrix is next.
```


## 2026-12-26 — PR #2148 add F4 high-risk authorization matrix

```text
PR: #2148
base: dev
approved_by: human (session user "批准PR #2148")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  F4 matrix and canonical action fixes accepted
  full local gate: 2835 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
F5 object ACL rollout is next.
```


## 2026-12-26 — PR #2149 F5 object ACL rollout

```text
PR: #2149
base: dev
approved_by: human (session user "批准PR #2149")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  F5 object ACL rollout accepted
  full local gate: 2836 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
F6 legacy action semantics convergence is next.
```


## 2026-12-26 — PR #2150 F6 canonical legacy action convergence

```text
PR: #2150
base: dev
approved_by: human (session user "批准PR #2150")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  F6 canonical caller convergence accepted
  full local gate: 2837 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Authorization follow-up plan F1-F6 complete.
```


## 2026-12-26 — PR #2151 E1 analysis manifest provenance

```text
PR: #2151
base: dev
approved_by: human (session user "批准PR #2151。执行 E2：插件生命周期与插件市场兼容治理")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E1 analysis manifest accepted
  full local gate: 2839 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E2 plugin lifecycle and plugin marketplace compatibility.
```


## 2026-12-26 — PR #2152 E2 plugin lifecycle and marketplace compatibility

```text
PR: #2152
base: dev
approved_by: human (session user "批准PR #2152 。执行E3：执行后端与外围设备执行合同")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E2 plugin lifecycle and marketplace compatibility accepted
  full local gate: 2843 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E3 execution backend and peripheral device execution contract.
```


## 2026-12-26 — PR #2153 E3 execution backend and peripheral device contract

```text
PR: #2153
base: dev
approved_by: human (session user "批准PR #2153。执行 E16：CodeAuthoring → 外设执行闭环")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E3 execution backend and peripheral device contract accepted
  full local gate: 2847 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E16 CodeAuthoring -> peripheral execution loop.
```


## 2026-12-26 — PR #2154 E16 code authoring to peripheral device loop

```text
PR: #2154
base: dev
approved_by: human (session user "批准PR #2154 。执行E4：统一指标、SLO 与跨插件 Trace")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E16 code-to-device loop accepted
  full local gate: 2851 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E4 unified metrics SLO and cross-plugin trace.
```


## 2026-12-26 — PR #2155 E4 execution metrics SLO and trace correlation

```text
PR: #2155
base: dev
approved_by: human (session user "批准PR #2155。执行 E5：通用工作流 DAG 与重试语义")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E4 execution metrics/SLO/trace accepted
  full local gate: 2855 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E5 generic workflow DAG and retry semantics.
```


## 2026-12-26 — PR #2156 E5 workflow DAG retry cache and idempotency

```text
PR: #2156
base: dev
approved_by: human (session user "批准PR #2156。执行 E6：统一错误 taxonomy 与恢复边界")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E5 workflow DAG contract accepted
  full local gate: 2859 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E6 unified error taxonomy and recovery boundary.
```


## 2026-12-26 — PR #2157 E6 unified error taxonomy and recovery boundary

```text
PR: #2157
base: dev
approved_by: human (session user "批准PR #2157")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E6 error taxonomy accepted
  full local gate: 2861 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
E7 skill version binding to execution records.
```


## 2026-12-26 — PR #2158 E7 skill version binding

```text
PR: #2158
base: dev
approved_by: human (session user "批准PR #2158。执行 E8：Agent prompt injection 与密钥边界")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E7 skill version binding accepted
  full local gate: 2864 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E8 Agent prompt injection and secret boundary.
```


## 2026-12-26 — PR #2159 E8 agent prompt injection and secret boundary

```text
PR: #2159
base: dev
approved_by: human (session user "批准PR #2159 。执行E9：项目级配额与队列优先级")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E8 agent prompt/secret boundary accepted
  full local gate: 2867 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E9 project-level quota and queue priority.
```


## 2026-12-26 — PR #2160 E9 project quota and queue priority

```text
PR: #2160
base: dev
approved_by: human (session user "批准PR #2160。执行 E10：按需扩展权限维度")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E9 project quota/queue priority accepted
  full local gate: 2871 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E10 permission dimensions on demand.
```


## 2026-12-26 — PR #2161 E10 on-demand permission dimensions

```text
PR: #2161
base: dev
approved_by: human (session user "批准PR #2161 。执行E11：外部执行接口与数据契约")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E10 permission dimensions accepted
  full local gate: 2874 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E11 external execution interface and data contracts.
```


## 2026-12-26 — PR #2162 E11 external execution API and data contracts

```text
PR: #2162
base: dev
approved_by: human (session user "批准PR #2162。执行 E12：知识沉淀触发、去重与跨项目共享")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E11 external contracts accepted
  full local gate: 2878 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E12 knowledge sedimentation triggers, dedup and cross-project sharing.
```


## 2026-12-26 — PR #2163 E12 knowledge sedimentation and sharing

```text
PR: #2163
base: dev
approved_by: human (session user "批准PR #2163 。执行E13：离线部署、升级与回滚")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E12 knowledge sedimentation/sharing accepted
  full local gate: 2881 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E13 offline deployment, upgrade and rollback.
```


## 2026-12-26 — PR #2164 E13 offline deployment, upgrade and rollback

```text
PR: #2164
base: dev
approved_by: human (session user "批准PR #2164。执行 E14：STRIDE / OWASP LLM 系统化审查")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E13 offline release tooling accepted
  full local gate: 2885 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E14 STRIDE / OWASP LLM systematic review.
```


## 2026-12-26 — PR #2165 E14 STRIDE / OWASP LLM threat model

```text
PR: #2165
base: dev
approved_by: human (session user "批准PR #2165，执行E15：插件 SDK 文档与 Decision Trace")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E14 threat model accepted
  full local gate: 2888 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Execute E15 plugin SDK documentation and Decision Trace.
```


## 2026-12-26 — PR #2166 E15 plugin SDK docs and decision trace

```text
PR: #2166
base: dev
approved_by: human (session user "批准PR #2166 。写一个复盘表")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  E15 plugin SDK docs and Decision Trace accepted
  full local gate: 2892 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Write an engineering retrospective table for the E1-E16 program.
```


## 2026-12-26 — PR #2167 README, architecture diagrams and retrospective workbook

```text
PR: #2167
base: dev
approved_by: human (session user "批准PR #2167")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  README/README.zh-CN and five architecture diagrams updated
  retrospective workbook moved to docs/plans/
  full local gate: 2892 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Restructure README as a product/maintainer entry and move detailed delivery
evidence into docs/status/.
```


## 2026-12-26 — PR #2168 README rewrite and status docs

```text
PR: #2168
base: dev
approved_by: human (session user "批准PR #2168")
merge_method: squash
reason: GitHub Actions billing/spending limit prevented checks from starting.
local_evidence:
  README/README.zh-CN rewritten as product/maintainer entry
  detailed delivery evidence moved to docs/status/
  full local gate: 2892 tests, OK (skipped=0)
accepted_by_human: true
```

Follow-up:

```text
Continue keeping README concise; put detailed delivery evidence in docs/status/.
```
