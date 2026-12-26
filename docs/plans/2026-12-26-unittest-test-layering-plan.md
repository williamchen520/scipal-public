# 2026-12-26 Unittest Test Layering Plan

## 1. Decision

采用更便宜的路径：**不引入 pytest，继续使用现有 unittest runner**，在 runner 上增加
layer 过滤。

不删除任何测试，不修改测试内部逻辑；只增加 layer 元数据和 runner 过滤。

```text
tests/test_layers.json
  module -> layer 的唯一来源

scripts/run_tests.py
  --layer unit|integration|smoke_fast|coldstart_smoke

scripts/plan_test_layers.py
  PR / tag / high-risk path -> layer plan
```

## 2. Current baseline

```text
default tests            2798
skipped                    0
env_gated entries         64
hidden in default         62
```

Already-known heavy tests:

```text
test_clean_machine_smoke        约 68.9s
test_guard_provenance           约 43.9s
test_no_bare_except             约 24.4s
test_code_graph_bindings        约 15.8s
test_select_limit_audit         约 14.5s
test_cross_schema_write_guard   约 7.4s
```

## 3. Four layers

| Layer | Meaning | PR default |
|---|---|---|
| `unit` | Default unit regression | run |
| `integration` | Route/API/PostgreSQL/runtime integration modules | run |
| `smoke_fast` | Small fast smoke tests | run |
| `coldstart_smoke` | Repository-wide audit / clean-start heavy tests | skip |

Environment dependencies remain a separate axis through the existing env suites:

```text
env-pg
env-runtime
env-os
e2e
perf-eval
```

Layer and environment family are not mixed.

## 4. Plan table

| Phase | Priority | Scope | Required action | Acceptance | Effort | Status |
|---|---|---|---:|---|---:|---|
| L0 | P0 | 基线与重型清单 | 复用 T0/T6 数据，确认重型测试和现有 2798 default 基线 | 基线数据可追踪；不删除测试 | S | DONE |
| L1 | P0 | Layer manifest | 新增 `tests/test_layers.json`；所有 test module 显式映射；新增 validator | 未知/缺失 module 直接失败；无隐式 layer | M | DONE |
| L2 | P0 | Runner layer 过滤 | `run_tests.py` / worker 支持 `--layer`；保留 `--suite`、`--modules`、结果模型 | 四层命令可用；默认 all 仍为 2798 | M | DONE |
| L3 | P0 | CI 条件执行 | 扩展 `classify_changes.py` 高危路径；`plan_test_layers.py` 输出 PR layer 计划；tag/release 强制 coldstart | 普通 PR 跳过 coldstart；tag/高危变更运行 coldstart | M | DONE |
| L4 | P1 | 加权分片 | 先只发现一次，再按历史耗时 LPT 分片 | 有明确收益再启用；否则默认 1 | M | DEFERRED |
| L5 | P1 | 文档与手册 | 输出 layer 清单、命令、CI 伪逻辑、开发者说明 | 开发者可照手册执行；不引入第二 runner | S | DONE |

## 5. Commands

```bash
python scripts/run_tests.py --layer unit
python scripts/run_tests.py --layer integration
python scripts/run_tests.py --layer smoke_fast
python scripts/run_tests.py --layer coldstart_smoke
```

Combined PR run:

```bash
python scripts/run_tests.py --layer unit,integration,smoke_fast
```

## 6. CI condition

```text
normal PR:
  run unit + integration + smoke_fast
  skip coldstart_smoke

tag / baseline release:
  run all four layers

high-risk change:
  migrations / bootstrap / module scan / sandbox init
  run all four layers
```

`--coldstart` remains explicit; tag detection uses `GITHUB_REF_TYPE=tag`.

## 7. Non-goals

```text
no pytest migration
no test deletion
no test internal logic edits
no parallel default change
no second runner
```

## 8. Status

```text
L0-L3 + L5 implemented
L4 weighted sharding deferred by T8 evidence:
  workers=4 was slower than serial; discovery must be optimized first
```
