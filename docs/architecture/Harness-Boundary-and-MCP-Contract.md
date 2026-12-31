# Harness 边界与 MCP 契约

> 状态：边界与 MCP 契约基线；H1–H4 已实现并通过验证记录见 §10；bundle 已挂载 harness gateway，但安装后的 DSH profile 仍需重装/重启并用 `SCIPAL_HARNESS_DSN` 完成凭证隔离。
> 基线：`dev@c2b5dbc2`
> 前置：仲裁独立化 A–D 已完成
> 目的：让项目和 Agent 更智能、更方便；不为 Harness 而 Harness。

## 1. 决策记录

### 接受

```text
SCI-Pal 不整体改造为 Harness 基座
采用主工作台 + 独立 Harness 试验台子模块
两条链路共享底层能力，但状态空间隔离
Harness 对外通过薄 MCP gateway 对接 DSH
内部组件继续使用 Port/Adapter，不强制 MCP
```

### 拒绝

```text
Harness = MCP 总线 + 调度内核 + 仲裁回路内核
```

拒绝理由：

```text
MCP 是协议，不是调度器
调度是执行能力，不是协议
仲裁是领域判决，不是测试 oracle
三者合成一个内核会重新制造耦合
```

### 不可谈判的约束

```text
仲裁回路必须独立
仲裁核心不得 import 任何 Agent / RAG / Harness
Harness 只能通过 ArbitrationPort 调用仲裁
```

这条是底线，不因 Harness 建设而改变。

## 2. 目的与非目标

### 目的

```text
让 DSH 能提交受控试验
让 Agent 行为可回归、可回放、可比较
让工具/插件接入有统一契约
让断言、trace、快照、审计复用现有能力
```

### 非目标

```text
不把主工作台改成 Harness
不把 Harness 做成新业务账本
不把仲裁塞进 Harness 内核
不让 Harness 自动批准 claim/发布 artifact
不为框架而框架
```

## 3. 分层

```text
DSH
  └─ MCP gateway（薄，外部边界）
       └─ Harness control plane
            ├─ TrialService       用例定义、提交、状态、取消
            ├─ SnapshotStore      输入/环境/版本快照
            ├─ AssertionEvaluator 确定性断言
            ├─ TraceStore         agent/tool 轨迹
            └─ ExecutionAdapter   本地 / Nextflow / TES
                 └─ ArbitrationPort（仅争议时调用）
```

职责：

| 层 | 负责 | 不负责 |
|---|---|---|
| MCP gateway | 对外协议、鉴权、参数映射 | 业务状态、调度、仲裁 |
| Harness | 试验、快照、断言、trace、回放 | 科研账本、仲裁判决 |
| Scheduler | 排队、租约、重试、取消 | 试验语义、断言 |
| Arbitration | 冲突证据/意见处置 | 测试通过/失败判定 |
| Assertion | 数值/契约/格式判定 | 冲突裁决 |
| Audit | 统一审计事件 | 业务状态机 |

## 4. 核心对象

```text
TrialSpec
  trial_id
  name
  fixture_ref
  agent_ref
  tool_policy
  assertions[]
  snapshot_policy

TrialRun
  run_id
  trial_id
  status
  snapshot_id
  started_at / finished_at
  result
  error

Snapshot
  snapshot_id
  dataset_hash
  tool_versions
  model_ref
  prompt_hash
  image_digest
  seed

Assertion
  assertion_id
  kind        exact / range / schema / tool_call / custom
  expected
  actual
  passed
  reason

TraceEvent
  run_id
  seq
  kind        agent / tool / assertion / error
  payload
  created_at
```

## 5. 状态隔离

Harness 使用独立 schema：

```text
harness.trials
harness.runs
harness.snapshots
harness.assertions
harness.trace_events
```

不复用：

```text
experiment_runs     科研实验
claims              科研 claim
arbitration.cases   仲裁争议
watch_profiles      文献监测
```

关联只通过 ID：

```text
run_id <-> snapshot_id
run_id <-> arbitration_case_id
run_id <-> artifact_id
```

两条链路：

```text
Harness 链路：固定输入、可复现、强断言、严格审计
工作台链路：开放对话、动态上下文、不套刚性状态机
```

禁止：

```text
把会话上下文写进 harness.snapshots
把 trial 状态写进 experiment_runs
让 Harness 直接改 claim 状态
```

## 6. MCP 契约

### 6.1 原则

```text
MCP 只暴露 Harness 控制面
不暴露 SCI-Pal 全部 35 个工具
长任务异步返回 run_id
fixture/snapshot/trace 用 resources
动作才用 tools
```

参考：

- [MCP Server Specification](https://modelcontextprotocol.io/specification/2025-11-25/server)
- [Inspect AI](https://inspect.aisi.org.uk/)
- [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness)

### 6.2 Tools

```text
harness.submit_trial
harness.get_run
harness.cancel_run
harness.get_trace
harness.replay_run
harness.compare_runs
harness.list_assertions
```

不超过 8 个。

### 6.3 Resources

```text
harness://fixtures/<fixture_id>
harness://snapshots/<snapshot_id>
harness://runs/<run_id>/trace
harness://runs/<run_id>/result
```

### 6.4 返回

```text
submit_trial -> {run_id, status}
get_run     -> {run_id, status, result, error}
get_trace   -> page of trace events
replay_run  -> {new_run_id}
compare_runs-> {diff, assertions}
```

### 6.5 错误

```text
invalid_request
not_found
permission_denied
raw_data_blocked
runner_unavailable
timeout
```

## 7. 谁执行被测 Agent

默认方案 A：

```text
DSH 运行 Agent
DSH 通过 MCP 使用 SCI-Pal 的 fixture/tool/assertion
SCI-Pal 记录 trace 与断言结果
```

方案 B（后续）：

```text
SCI-Pal 在 sandbox 中运行 Agent
需要额外的 agent runtime / 进程隔离 / 凭据管理
```

第一版只做 A，不把 DSH 塞进 SCI-Pal。

## 8. 断言与仲裁分离

```text
AssertionEvaluator
  输入：expected + actual
  输出：passed/failed + reason
  确定性、无模型判断

ArbitrationPort
  输入：ArbitrationCase
  输出：ArbitrationDecision
  只在冲突证据/意见时调用
```

禁止：

```text
Assertion 调用 Arbitration
Harness 直接写 arbitration.cases
Arbitration import Harness
```

## 9. 数据与权限

```text
harness run 默认 raw 数据
models: local
cloud: false
```

```text
workspace_id 必填
run 级 idempotency_key
单 run 单 active worker
snapshot 不可变
artifact 内容寻址
```

不把原始数据写入 trace；trace 只存脱敏摘要和引用。

## 10. 分阶段

### H0 设计（本文件）

```text
确认边界、MCP 契约、状态模型
不写代码
```

### H1 Harness 内核

```text
TrialService
harness schema
SnapshotStore
AssertionEvaluator
无 MCP
```

状态：**H1a DONE #1373 / H1b DONE #1374**，migration 089。

### H2 MCP gateway

```text
薄 server
8 个 tools
resources
异步 run_id
```

状态：**DONE #1375**，tools=8，resource templates=4。

### H3 执行适配

```text
local adapter
Nextflow / TES
```

状态：**H3a DONE #1376**（local adapter + TrialRunner）；Nextflow/TES 留 H3b。

### H4 DSH 回归

```text
fixture 灌入
trace
replay
compare
```

状态：**VALIDATED #1383**（真实 MCP stdio 回归），tools=8，resource templates=4。

DSH 回归闭环：

```text
harness_list_trials
harness_submit_trial -> run_id
DSH 运行 agent，得到 actual
harness_evaluate_run(run_id, actual)
harness_get_trace(run_id)
harness_replay_run(run_id, actual2) -> run_id_2
resource harness://runs/<a>/compare/<b>
```

## 11. 验收

```text
Trial 可提交、可取消、可查询
Snapshot 不可变且可追溯
Assertion 不依赖模型
Trace 不含原始敏感数据
Harness 不 import claims/review
仲裁只通过 ArbitrationPort
MCP 工具 <= 8
DSH 不需要挂载全部 SCI-Pal 工具
```

## 12. 待确认

```text
1. harness schema 是否独立（推荐是）
2. trace 存储用 JSONB 事件还是文件
3. fixture 放 artifact_manifest 还是独立 fixture store
4. replay 语义：严格复现 / 尽力复现
```

默认建议：

```text
独立 harness schema
trace 用事件表 + JSONB
fixture 走 artifact_manifest
replay 标记 deterministic / best_effort
```

## 13. 一句话结论

```text
Harness 是受控试验控制面。
MCP 是它的外部门。
调度是它的执行底座。
仲裁是它可选调用的领域服务。
四者不能合成一个内核。
```

## 14. H5.6 Materialization assertions

`MaterializationAdapter` 连接 H5.4/H5.5 与 Harness：

```text
TrialSpec.fixture_ref -> H5.4 result JSON（bundle + workspace_path）
  -> MaterializationAdapter
  -> H5.5 validate_bundle_in_sandbox
  -> scipal.harness_materialization.v1 actual
  -> evaluator assertions / trace / replay / compare
```

新增断言：

```text
materialization_files
materialization_entrypoint
materialization_dependencies
materialization_execution
materialization_artifacts
output_contains
output_not_contains
```

`materialization_assertions(...)` 生成标准断言集。失败阶段写入 actual：

```text
materialization    bundle hash/id、workspace 文件集、size/hash 等预检失败
execution          image、依赖、entrypoint、tests 等 sandbox 执行失败
```

`compare_runs` 返回额外的 `materialization`：

```text
same / same_bundle_hash / changed_fields
left_fingerprint / right_fingerprint
```

指纹不包含耗时、duration 和原始 stdout；它绑定 bundle hash、失败阶段、依赖
安装情况、entrypoint/tests 退出状态和 artifact hash。没有新增 MCP tool 或
数据库表，现有 `harness_evaluate_run` 可直接评估这些断言。
