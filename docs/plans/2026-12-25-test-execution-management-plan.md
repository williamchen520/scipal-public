# 2026-12-25 测试运行管理与资源分配实现计划

## 1. 决策

在继续授权开发之前，先把测试运行管理规范化。

```text
授权 A2 暂停
  -> 先完成 T0-T6
  -> 通过测试管理验收
  -> 再恢复授权 A2
```

本阶段的目标不是建设复杂的测试平台，而是建立一套可预测、可隔离、
可审计的测试运行方式。

## 2. 当前状态

```text
默认测试套件        2892 tests
默认 skipped        0
环境门控测试        62
环境运行方式        env_gated + 显式 env file
完整本地门禁        约 9-10 分钟
测试主体耗时        约 6-8 分钟
执行方式            unittest discover 顺序执行
CI runner           self-hosted Windows
测试结果            per-test JSON + duration
flaky report        脚本存在，但历史写入尚未成为标准流程
```

当前不足：

```text
没有全局 full-gate 独占锁
没有 suite 选择与分片
没有测试进程级并发限制
没有显式环境测试运行入口
没有测试库/schema 隔离策略
没有按资源类型排队
没有慢测试/失败资源画像
```

## 3. 原则

```text
默认套件必须 skipped=0
环境测试必须显式运行
全量门禁不能被并发资源竞争污染
失败不能被自动重试掩盖
测试隔离优先于并行加速
测试结果必须能绑定 commit / tree
```

## 4. 测试分类

```text
unit-default
  无外部服务，本地快速回归

env-pg
  PostgreSQL / 测试数据库 / 迁移相关

env-runtime
  Docling、Nextflow、模型/检索器运行时依赖

env-os
  symlink / OS 权限 / 文件系统边界

e2e
  浏览器 Playwright、Docker/Nextflow 端到端

perf-eval
  性能、评测、长时间运行的验证
```

分类必须有机器可读的来源；不能只靠目录名或人工记忆。

## 5. 实现计划表

| Phase | Priority | Scope | Required action | Acceptance | Effort | Status |
|---|---|---|---:|---|---:|---|
| T0 | P0 | 基线与清单 | 统计按模块/测试的耗时、慢测试、失败资源；盘点 62 个环境测试及其环境依赖 | 基线报告落盘；慢测试和环境测试清单可追踪 | S | DONE |
| T1 | P0 | 测试分类 | 定义 suite 元数据（unit/default、env-pg、env-runtime、env-os、e2e、perf-eval）；每个 env_gated 测试登记环境族 | 每个测试属于明确 suite；无法分类的测试显式失败 | M | DONE |
| T2 | P0 | Runner | 扩展 `scripts/run_tests.py`：`--suite`、`--env-file`、`--workers`、`--shard`、`--timeout`、`--lock`；保持 JSON 结果格式兼容 | 单进程与 shard 结果一致；超时/配置错误清晰失败 | L | DONE |
| T3 | P0 | 资源控制 | 增加全局 full-gate 锁；定义 CPU/内存/worker 上限；Docker 项目名/端口隔离；GPU 测试串行 | 两个 full gate 不能同时污染同一 checkout；worker 数量可配置 | M | DONE |
| T4 | P0 | 测试数据库隔离 | 定义 test DB 命名和 schema 策略；每次 env 运行使用独立 test database/schema；禁止 production DSN | 环境测试数据库可创建/清理；并发 shard 不共享可变数据 | L | DONE |
| T5 | P0 | 环境测试入口 | 新增独立 env suite 运行入口；把 62 个 env-gated tests 纳入显式运行清单；默认 suite 仍 0 skipped | 未配置环境时默认 suite 通过；配置后 env suite 能执行并输出独立报告 | M | DONE |
| T6 | P0 | 观测与 flaky | 写入测试历史；慢测试报告；flaky candidate 报告；禁止自动重试；保留失败日志和资源信息 | 每次运行产生 commit-bound duration/results；flaky 只报告不掩盖 | M | DONE |
| T7 | P1 | 本地/CI 接入 | local gate 使用 T3 锁与 T2 runner；PR 采用受影响测试快速路径；合并前跑完整默认 suite | 本地与 CI 使用同一 runner/结果模型；默认 full suite 完整执行 | M | DONE |
| T8 | P1 | 并行化 | 在 T1-T4 完成后评估进程级 shard；默认 worker 限制为 `min(4, cpu/2)` | 并行结果与串行一致；工具有收益才启用，否则保持默认 1 | L | DONE |
| T9 | P2 | 清理 | 文档化 suite、资源策略、故障处理；清理重复/过时 runner 逻辑 | 测试运行手册可操作；没有第二套隐式运行方式 | S | DONE |

## 6. 目标 Runner 设计

```bash
python scripts/run_tests.py --suite unit
python scripts/run_tests.py --suite env --env-file <test.env>
python scripts/run_tests.py --suite unit --workers 4 --shard 1/4
```

原则：

```text
每个 shard 独立进程
每个进程独立 temp directory
每个 shard 独立测试数据库/namespace
结果按测试 ID 合并
不自动重试失败测试
```

## 7. 资源分配策略

### 7.1 worker 上限

```text
默认：min(4, max(1, cpu_count // 2))
允许显式配置：SCIPAL_TEST_WORKERS
不得让 worker 数超过可用 CPU 与内存预算
```

### 7.2 full gate 锁

```text
同一 checkout 同一时间只允许一个 full gate
锁文件放在 ignored artifacts/ 下
超时未释放时报告 stale lock，不静默删除
```

### 7.3 测试数据库

```text
每个 env run 使用独立 test database 或 schema
名称必须明确含 test 标记
禁止 scipal_core / scipal_rebuild / scipal_code / scipal_docs / scipal_trace
结束时清理或保留明确标记的失败现场
```

### 7.4 外部资源

```text
Docker：独立 project name + 随机端口
PostgreSQL：独立 database/schema
模型/GPU：单独串行资源队列
Playwright：独立浏览器/临时 profile
```

## 8. 观测与失败处理

每次运行输出：

```text
commit / tree
suite / workers / shards
tests_run
tests_skipped
failures
duration_seconds
slow_tests
environment
```

失败处理：

```text
失败立即保留 results 和日志
不自动重试
flaky 只在历史报告中标出
超时、资源不足、测试失败使用不同退出原因
```

## 9. 授权恢复条件

授权 A2 在以下条件全部满足后恢复：

```text
[ ] T0 baseline 完成
[ ] T1 测试分类完成
[ ] T2 runner 支持 suite/env/workers/shard/lock
[ ] T3 全局资源锁和 worker 策略生效
[ ] T4 测试数据库隔离完成
[ ] T5 env suite 可显式运行
[ ] T6 测试历史和 flaky 报告接入
[ ] 默认 suite 仍为 2892 tests, skipped=0
[ ] full local gate 完整通过
```

T8 并行化不是 A2 恢复的强制前提；T8 可以在此后评估。

## 10. 非目标

```text
不引入 Kubernetes 或外部调度平台
不默认启用自动重试
不把 staging 数据库当作默认测试数据库
不为了速度跳过完整回归
不把环境测试隐藏成 skipped
```
