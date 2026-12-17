# SciPal Personal Edition 打磨计划表

> 日期：2026-12-17  
> 状态：planning / 未实现  
> 范围：Personal / Solo 版本；Enterprise 版本暂不开发  
> 前置约定：Personal 仓库继续使用当前 `sci-pal`；`scipal-enterprise` 保持空仓库，待 Personal baseline 稳定后再导入。
> 前端架构与前端计划见：[2026-12-17 前端架构设计与计划表](2026-12-17-frontend-architecture-plan.md)

---

## 0. 固定架构约束

以下约束不因 Personal 优化而改变：

```text
1. SciPal 是 Agent 管理平台 / 运行时宿主，不是把 RAG 和 Agent 写死在核心里的单体。
2. 文献 RAG 是插件；生信 Agent 是插件；其他 Agent / RAG 也按插件接入。
3. 每个插件可以独立配置模型 provider / model / API key；
   文献 RAG 和生信 Agent 可以使用不同的大模型 API，不要求共用同一个模型。
4. 审计链横跨所有 Agent / RAG / 插件；
   插件不能绕过审计，不能在关闭审计的情况下运行。
5. 审计事件记录 plugin_id / run_id / evidence_refs / model 调用元数据；
   不把 API key 或原始敏感数据写进审计。
6. DSH 是维护者的构建工具，不是运行时插件，也不是运行时依赖。
7. Personal 模式允许一个 human owner 持有多个角色；
   Agent 永远不能自批。
8. 插件数量不是固定为两个；
   Literature RAG 和 Bio Agent 只是首批验证插件，
   后续可以有更多 Agent / RAG / 工具插件；
   SciPal 的插件接口和运行时必须按 N 个插件设计。
```

### 0.1 插件模型 API 边界

```text
首批验证插件（不是插件数量上限）：

Literature RAG 插件
  model_provider: 独立配置
  model_id: 独立配置
  api_key_ref: 独立 secret 引用
  retrieval/index: 独立实例

Bio Agent 插件
  model_provider: 独立配置
  model_id: 独立配置
  api_key_ref: 独立 secret 引用
  tool/runtime: 独立执行配置

Audit Chain
  横跨 Literature RAG / Bio Agent / 其他插件
  记录插件身份、模型调用摘要、证据引用、人工决定
  不持有模型 API key
```

这里“独立模型 API”默认指不同的本地/受控模型 endpoint；外部模型 API 只允许用于明确批准的非敏感场景。

### 0.2 运行时编排和插件调用

DSH 不负责运行时协作。SciPal 自己负责：

```text
Plugin Registry
  -> Workflow Orchestrator
  -> Task Scheduler / Queue
  -> Plugin Invoker
  -> Model Gateway
  -> Evidence / Context Bus
  -> Human Gate
  -> Audit Chain
```

插件之间通过有类型的调用协作，不共享隐式聊天上下文：

```text
PluginInvocation
  plugin_id / capability / caller / task_id / run_id
  input / provenance / policy

PluginResult
  status / outputs / evidence_refs / citations
  model_metadata / audit_event_id
```

插件 manifest 至少声明：

```text
plugin_id
kind: rag | agent | tool | service
version
capabilities
input_schema / output_schema
model_binding（provider / model / key ref）
data_scopes
health / timeout / quota
audit 要求
```

运行时编排器是确定性的 Task/DAG/状态机；可选的 Planner Agent 只能提出拆分建议，不能批准、不能绕过人工 gate、不能替代编排器。

### 0.3 企业后续的插件规模约束

Personal 先用 Literature RAG 和 Bio Agent 验证，但接口不能写死为两个插件。将来 Enterprise 会有更多：

```text
更多 RAG（文献、工具文档、代码、内部指南）
更多 Agent（生信、医学、质控、实验设计、监测）
更多工具/服务插件（ELN、protocols.io、LIMS、HPC、文件/样本系统）
```

因此 Personal 阶段就要保持：

```text
插件可发现、可注册、可启停
capability 路由，不按插件名称硬编码
插件独立 model_binding 和 secret 引用
插件独立 data scope / 权限边界
插件失败隔离、超时、降级；不拖垮其他插件
所有插件调用统一进入 Evidence / Audit
插件版本和 manifest 可追溯
```

Personal 现在不实现企业级配额/组织管理，但不要把插件模型设计成“两个固定插件”。

### 0.4 两层闭环：Agent 任务内环 + Orchestrator 全局环

不是二选一：Agent 负责“这个任务做完”，SciPal Orchestrator 负责“接下来做什么”，Human 负责批准，Audit 负责把动作连起来。

```text
Orchestrator 全局环
  Protocol -> Planner 建议 -> WorkPackage / Task DAG
  -> dispatch -> Agent TaskResult
  -> validate / join / review / retry / replan
  -> Human Gate / Arbitration
  -> Report / Audit

Agent 任务内环
  prepare -> act -> observe -> bounded retry -> TaskResult
```

#### 0.4.1 Agent 任务内环

Agent 可以在单个 Task 内做：

```text
读取任务上下文
局部规划
调用工具 / RAG / 模型
读取 observation
局部重试
写 checkpoint
提交 TaskResult
```

但必须有边界：

```text
max_steps
max_tool_calls
max_model_calls
timeout
token / cost budget
allowed_tools
allowed_data_scope
```

Agent 不能：

```text
擅自修改全局 DAG
擅自新增跨任务依赖
擅自关闭全局 incident
擅自批准 ToolContract / ToolRelease
擅自签报告
无限重试或无限创建子 Agent
```

#### 0.4.2 Orchestrator 全局环

Orchestrator 拥有：

```text
全局 Task DAG
Task / attempt 状态机
依赖关系
任务派发
超时 / retry / failure policy
join / replan
人工 gate 路由
全局 correlation_id
最终 Report 组装
```

Orchestrator 决定：

```text
继续下一个任务
retry 当前任务
重新规划
创建 incident
进入 human gate
进入 arbitration
结束流程
```

Planner Agent 可以提出拆分建议，但不能替代确定性状态机，不能批准，不能绕过人工 gate。

#### 0.4.3 权限和状态归属

| 对象 | 拥有者 | 不拥有 |
|---|---|---|
| 全局 Task / DAG | Orchestrator | Agent |
| 单任务局部计划 | Agent | Orchestrator 不替代每步推理 |
| Agent 内部工具调用 | Agent / Plugin Invoker | 不能绕过审计 |
| TaskResult | Agent 提交 | 不能自行当成全局结论 |
| 全局 retry / replan | Orchestrator | Agent 不能无限自我循环 |
| Human Gate | Human + Orchestrator 路由 | Agent 不能批准 |
| Evidence / Audit | 共享审计链 | 任一插件不能独占 |
| 最终 Report | Orchestrator / Integration Task | 单个 Agent 不能直接签 |

#### 0.4.4 TaskResult 契约

Agent 每次 attempt 必须返回结构化结果：

```text
TaskResult
  task_id
  attempt_id
  run_id
  status: succeeded | failed | needs_human | blocked
  outputs
  evidence_refs
  artifacts
  incident_refs
  model_metadata
  budget_used
  next_action_proposal（可选，仅建议）
```

Agent 不能“沉默成功”；失败也必须形成 TaskResult / incident，由 Orchestrator 决定 retry / repair / human gate。

#### 0.4.5 跨 Agent 和长任务

任务内工具型调用可以由 Plugin Invoker 完成，但必须记录 caller / plugin_id / task_id / run_id / evidence_refs / audit_event_id。

跨 Agent / 跨任务委派必须回到 Orchestrator：

```text
Agent A
  -> 提出 child task / delegation proposal
  -> Orchestrator 创建 Task B
  -> Agent B 独立执行
  -> Task B 结果回到 Orchestrator
```

长任务采用异步 job：

```text
Agent 提交 Task / BioRun
  -> 返回 job_id / run_id / checkpoint
  -> Orchestrator 跟踪
  -> worker / site runner 异步执行
  -> 完成后事件回到 Orchestrator
```

Agent 不需要持有长任务的执行线程；Orchestrator 持有流程状态，worker 持有计算执行状态。

#### 0.4.6 审计链跨层

统一审计链记录：

```text
Agent 内部事件：
  step / tool_call / model_call / checkpoint / evidence / failure

Orchestrator 事件：
  task_created / task_dispatched / task_result_received
  join / retry / replan / human_gate / arbitration_route

人工事件：
  approve / reject / signoff / arbitration decision
```

共同字段：

```text
task_id
attempt_id
run_id
parent_task_id
correlation_id
plugin_id
evidence_refs
model_metadata
```

插件和 Agent 不能关闭审计，不能“成功但不记录”。

#### 0.4.7 DSH 与 SciPal Orchestrator 的区别

```text
DSH:
  面向代码
  coding agent loop
  edit / test / patch
  构建时使用

SciPal Orchestrator:
  面向研究任务
  WorkPackage / Task DAG
  Protocol / BioRun / ELN / RAG / Agent
  Human Gate / Audit
  运行时使用
```

SciPal 可以借鉴 DSH 的 agent loop / tool invocation / bounded retry 模式，但不能把 DSH 当运行时编排器。DSH 只用于开发 SciPal Orchestrator 和插件本身。

### 0.5 复用现有 RAG 控制面、任务队列和 Bio 执行底座

SciPal 已经有可复用的控制面和执行基础，不重新造一套：

#### 0.5.1 现有资产

| 现有组件 | 现有能力 | 新 Orchestrator 复用什么 |
|---|---|---|
| `services/rag_control` | gateway / plans / assignments / models / ledger / adjudication / finalization / signing | RAG provider、model binding、RAG plan、evidence ledger、RAG 评审和签封 |
| `services/scheduler` | `agent_tasks` 队列、worker lease、heartbeat、retry、HITL、task trace | durable task queue、claim/lease、重试、human waiting、任务 trace |
| `routes/agent_tasks.py` | create/detail/cancel/decision API | 任务创建、取消、人工 decision、idempotency |
| `services/runtime` | BioCase / TaskGraph / BioRun / step / checkpoint / incident / repair | 生信执行和执行证据；不要把 BioRun 再包成另一套任务表 |
| `services/rag_control/ledger.py` | evidence / artifact ledger | 跨插件 EvidenceRef / artifact 关联 |
| `scheduler/hitl.py` | waiting_human / approve / reject / rerun | 人工 gate 的基础状态机 |
| `audit_events` / `task_trace` | 平台审计和任务 trace | 统一 correlation，后续不再产生割裂的日志孤岛 |

现有 RAG 控制面：

```text
provider / model binding
  -> RAG gateway
  -> rag_plans (proposed / approved / dispatched)
  -> worker lease / heartbeat
  -> evidence ledger / adjudication / finalization / signing
```

它不是“通用 agent workflow engine”，但已经提供了：

```text
plan hash
human approval
dispatch
lease
evidence
finalization
audit
```

这些模式应被 Orchestrator 复用，而不是重新实现。

#### 0.5.2 复用边界

```text
复用：
  agent_tasks / worker / lease / retry
  scheduler/hitl
  rag_control gateway / model binding / plans / ledger
  BioRun / checkpoint / incident
  audit / evidence / human action

新增：
  StudyExecutionGraph / WorkPackage / TaskDependency
  Plugin Registry / Plugin Invoker
  TaskResult / attempt / correlation
  Orchestrator adapter
  multi-plugin capability routing

不重写：
  第二个任务队列
  第二个 worker 系统
  第二个 RAG gateway
  第二个 model binding registry
  第二个 evidence ledger
  第二个 audit chain
```

#### 0.5.3 设计矛盾已修正

此前 scheduler 设计文档和 client 注释使用：

```text
DSH = orchestration and interaction
HTTP client for DSH orchestration
```

现已统一为：

```text
DSH = 构建时 coding tool
SciPal Orchestrator = runtime orchestration
SciPal API = task control plane
Worker = execution
```

DSH 只作为构建时 coding tool；现有 `agent_tasks` / worker / HITL / task trace 保留，上层运行时调用者是 SciPal Orchestrator。

#### 0.5.4 已发现的复现缺口

```text
1. routes/agent_tasks.py 接受的 task type：
     literature_review / paper_analysis / code_rag / evidence_check / hypothesis_collect
   当前 worker 只处理：
     paper_analysis / hypothesis_collect / code_rag
   literature_review 和 evidence_check 需要补齐执行分支，或从 API 类型中明确移除。

2. task_trace 是任务级 JSONL；平台 audit 是 audit_events / HMAC。
   需要统一 task_id / run_id / plugin_id / attempt_id / correlation_id / evidence_refs。

3. rag_control.plans 是 RAG 专属 plan，不应直接扩张为所有研究任务的 WorkPackage DAG。
   RAG plan 留在 RAG 控制面；StudyExecutionGraph 是 Orchestrator 上层对象。
```

#### 0.5.5 DSH / 开源参考

```text
参考 DSH：
  plan -> act -> observe -> result
  tool invocation
  bounded retry
  task trace / HITL
  不作为运行时依赖

参考开源：
  LangGraph：Agent 内部状态图 / tool loop / HITL 模式
  Temporal：Enterprise 阶段的长任务 durable workflow 参考
  Prefect / Dagster：数据 pipeline 参考，不是 Agent 审批链替代
  Ray：并行计算参考，不作为全局任务/审计状态中心
  AutoGen / CrewAI：多 Agent 协作模式参考，不把自由对话当权威状态
```

Personal 阶段不引入重型 orchestration 框架，优先复用现有 PostgreSQL task queue / worker；Enterprise 再评估 Temporal / LangGraph 的局部增强。

#### 0.5.6 目标结构

```text
                SciPal Orchestrator
        ┌──────────────────────────────┐
        │ StudyExecutionGraph / Task DAG│
        │ Task / Attempt / retry / join │
        │ Plugin Invoker / HITL          │
        └──────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
  RAG Control      Agent Task     Bio Runtime
  Gateway/Plans    Worker/HITL    TaskGraph/BioRun
        │              │              │
        └──────────────┴──────────────┘
                       ▼
             Evidence / Audit Chain
```

核心原则：

```text
把现有 RAG 控制面、agent task queue、BioRun、HITL 和审计链接成运行时编排层；
不要从零再造一个 DSH，也不要再造一套与现有系统平行的基础设施。
```

### 0.6 模型输入与人类裁决硬约束

以下约束适用于 Personal / Solo；详细来源见 04 / 06 / 08：

```text
INV-P1 本地/受控模型优先
  默认模型 provider 是本地超算或受控 endpoint；
  原始敏感数据不得发往外部云模型；
  本地模型不可用时 fail closed，不自动 fallback 到外部 API。

INV-P2 原始敏感数据不进入模型
  模型前只接收受控 study view、聚合特征或去标识化特征；
  原始 PHI、原始基因组数据、受控影像留在数据持有方/受控环境。

INV-P3 标识符 pseudonymization
  样品名、分组名等替换为 per-study keyed pseudonym / surrogate ID；
  禁止只用无密钥普通 hash；
  真实 ID <-> pseudonym 映射只存在受控数据保险库；
  映射不进入模型、日志、审计和普通前端。

INV-P4 统一 Model Gateway
  所有插件/Agent 模型调用必须经 Model Gateway；
  调用前检查 data classification / egress policy；
  插件不能绕过 Gateway 或自行 fallback 外部 API。

INV-P5 AI 辅助、人类裁决
  AI 提供辅助分析、候选结论和资料，不自动成为最终结论；
  Agent 不能自批、自签、不能宣布科学有效性；
  Personal owner 可以 self-approval，但必须显式标记；
  execution / validation / review / human decision / approval 状态分离。

INV-P6 模型调用审计最小化
  记录 provider / model / version / plugin / run / data classification /
  pseudonym map version / status / token-cost metadata；
  不记录原始 prompt / PHI / 真实 sample ID / API key。
```

注意：hash 掉名字不等于匿名化；genomic / clinical data 仍可能再识别。高风险数据只做本地计算，模型只接触聚合结果或受控特征。

### 0.7 运行时 Operation / 幂等 / 副作用硬约束

```text
INV-R1 幂等单元
  幂等单元不是 Task / Attempt，而是 Operation；
  Task -> Attempt -> Operation -> Receipt；
  同一个 Operation 跨 retry 保持同一个 idempotency_key。

INV-R2 效果声明
  ToolContract / PluginManifest 每个 action 必须声明：
    effect_class: read_only | idempotent_write |
                  external_side_effect | irreversible
    idempotency_support / idempotency_key_required
    receipt_schema / cancel_semantics
    compensation_supported / external_operation_id_field

INV-R3 持久化幂等
  调用副作用前先持久化 intent / Operation / idempotency_key；
  不得依赖内存 dict / Redis / worker 局部变量；
  worker 重启后可以对账和恢复。

INV-R4 retry 分类
  transient -> 按策略重试
  permanent / input / contract / auth -> failed，不重试
  unknown_outcome -> 不自动重试，先查询/对账
  side_effect_conflict -> 拒绝并告警

INV-R5 cancel / compensation
  cancel_requested 不等于已取消；
  committed 不能显示 cancelled；
  补偿由 ToolContract 声明，不可逆动作禁止自动补偿。

INV-R6 Personal 副作用边界
  Personal 默认只允许本地/公开/沙箱动作；
  真实 HPC / ELN / 湿实验等高风险副作用默认留 Enterprise/受控环境。
```

最先补的三项：

```text
1. ToolContract / PluginManifest effect_class
2. 持久化 Operation / idempotency store
3. worker retry 分类（transient / permanent / unknown_outcome）
```

### 0.8 实现前进度门禁（G1–G3）

以下不是继续发散的架构议题，而是进入 P0.21–P0.23 前必须关闭的进度边界。每个门禁都必须有明确产出，而不是“继续讨论”。

| Gate | 待确认问题 | 必须产出 | 阻塞任务 | 关闭条件 | 状态 |
|---|---|---|---|---|---|
| G1 | 现有 runtime action 的 effect_class 清单 | 当前 action 清单 + 每个 action 的 effect_class / 幂等 / cancel / compensation 初判 | P0.21、P0.23 | 每个 action 有分类；未接入的 ELN/湿实验明确标记 | CLOSED |
| G2 | HPC scheduler 是否支持幂等提交 / job 查询 | Slurm/PBS 等 scheduler 的能力结论；支持幂等则给 key/job 查询方式；不支持则给出 unknown_outcome 与对账方案 | P0.22、P0.23 | 有可验证的提交/查询/对账结论 | CLOSED (fallback) |
| G3 | Operation 表放在哪个 migration / service 边界 | 表归属、migration 位置、service 层、worker/runner 调用边界 | P0.22 | 产出最小 schema 和 owner，不需要再讨论表位置 | CLOSED |

门禁关闭节奏：

```text
G1 -> 关闭后进入 P0.21（effect_class 声明）
G3 -> 关闭后进入 P0.22（Operation / 幂等存储）
G2 -> 关闭后进入 HPC 集成与 P0.23 的 unknown_outcome 分支
```

三项门禁都只要求“可执行的结论”，不要求先实现完成：

```text
G1 输出 action inventory
G2 输出 scheduler 能力与 fallback 结论
G3 输出 migration / service 边界
```

G1 action 初判：

```text
paper_analysis       read_only
hypothesis_collect   idempotent_write
code_rag             idempotent_write（artifact）
scanpy local tool    idempotent_write（checkpoint/artifact）
HPC submit           external_side_effect
site job             external_side_effect
ELN / LIMS / wet lab irreversible（尚未接入）
legacy ToolContract  effect 缺失时按 unknown / unclassified 处理，
                     不自动重试
```

Action inventory 事实源：

```text
docs/architecture/runtime-action-inventory.json
docs/architecture/Runtime-Action-Inventory.md
```

PluginManifest effect 字段已补两套：

```text
services/plugins/contracts.py  YAML 端口插件
plugins/sdk.py                 TOML 路由插件
现有 8 个 YAML + 3 个 TOML 清单已显式声明
缺失字段的 legacy manifest 仍默认 unknown，不自动重试
```

G2 结论：

```text
Slurm sbatch 没有原生幂等提交；TES 使用 name，但当前没有按名查询实现。
因此不假设 exactly-once：
  HpcBioRunner 使用 deterministic job dir / job name；
  submit 异常或超时进入 unknown_outcome / 对账；
  HPC runner 与 Operation 的完整接线列为后续工作。
```

G2 后续实现：

```text
SlurmScheduler.find(job_name) 已补：squeue/sacct 按 job name 查询。
HpcBioRunner 已接 OperationRegistry：
  提交前预留并标记 dispatched；
  成功提交后写 committed receipt；
  submit 异常时先 find，查到则恢复，查不到才标记 unknown_outcome；
  TES 仍无按名查询实现，保持 fallback。
run_worker 已按 transient / permanent / unknown_outcome 分类决定 retry。
configured_runner() 已支持 SCIPAL_BIO_RUNNER=hpc：
  SCIPAL_HPC_SCHEDULER=slurm|tes
  SCIPAL_HPC_JOB_ROOT / SCIPAL_BIO_NEXTFLOW_BIN / SCIPAL_BIO_WORK_DIR
  始终注入 OperationRegistry
HPC config smoke 脚本：
  scripts/hpc_config_smoke.py
  只检查 runner/scheduler/job_root/OperationRegistry，不提交作业
TES 已支持 find(job_name)：
  GET /tasks?name=... 并过滤匹配 name 的 task
中央 SiteJobRegistry.enqueue 已接 OperationRegistry：
  使用 site:<idempotency_key> 预留 / committed receipt
  SiteRunner 保持 site 侧数据库隔离，不直接访问 OperationRegistry
  unknown_outcome / dispatched / committed 无 receipt 时：
    按 run_request.idempotency_key 查找已有 site_jobs；
    找到则恢复并写 committed receipt；
    找不到才继续保持 unknown_outcome / 抛出错误
  site_jobs idempotency 查找已补表达式索引：
    deploy/sql/130_site_jobs_idempotency_index.sql
Operation read model 服务层已补：
  OperationRegistry.list / list_attempts / list_receipts / get_detail
  HTTP route 已获批准并添加：
    GET /api/bio/operations
    GET /api/bio/operations/<operation_id>
Operation 写语义服务层已补，HTTP 写路由已获批准并添加：
  retry: failed -> requested；unknown/committed 不允许
  cancel: requested -> cancelled；dispatched/committed/unknown 不允许
  POST /api/bio/operations/<operation_id>/retry
  POST /api/bio/operations/<operation_id>/cancel
worker 消费 retried requested Operation：
  requeue_retried_runs():
    扫描 requested + external_side_effect + 非 site 前缀
    关联 failed experiment_runs
    清理 runner_job_id / lease / error 并重新 queued
  run_worker 仅对 HPC runner 调用
  requeue_retried_site_jobs():
    扫描 requested + site: 前缀 + failed site job
    重置 site job 为 queued 并写 committed receipt
  run_worker 每次 run_once 都消费 site retry
HPC explicit retry:
  deploy/sql/131_runtime_operation_retry.sql 记录 retry_count
  HpcBioRunner 在 retry_count>0 时归档旧 attempt 目录并重新提交
  scripts/hpc_retry_smoke.py 提供离线 smoke（不连 DB / 不提交真实调度器）
P0.22/P0.23 closure:
  OperationRegistry.mark 在同一事务内 upsert runtime_operation_attempts
  并在 receipt 存在时写 runtime_receipts
  分类：transient 可重试；permanent / unknown_outcome / side_effect_conflict 不自动重试
```

G3 结论：

```text
migration: deploy/sql/129_runtime_operations.sql
service:   services/runtime/operations.py
tables:    runtime_operations / runtime_operation_attempts / runtime_receipts
key:       (workspace_id, idempotency_key) unique
```

---

## 1. Personal 版本目标

Personal 版本服务：

```text
一个研究者 / 生信开发者 / 算法开发者
在自己的机器或小团队环境里
用 DSH 持续扩展工具
用 SciPal 管理方案、数据边界、执行、证据、仲裁和审计
```

目标不是把所有企业能力放进 Personal，而是让 Personal 小而完整、可迁移、可长期运行。

---

## 2. 计划表

| ID | 优先级 | 工作流 | 交付物 | 验收标准 | 状态 |
|---|---|---|---|---|---|
| P0.1 | P0 | 可搬迁审计 | 列出所有硬编码路径、外部目录、env、数据、模型和本地服务依赖 | 每一项有替代配置或明确说明 | DONE (scripts/portability_audit.py + docs/audits/Personal-Portability-Audit.md) |
| P0.2 | P0 | 配置模板 | `.env.example`、路径配置、模型/插件配置说明 | 不把密钥写进仓库；新机器可生成配置 | DONE (.env.example + check/write script) |
| P0.3 | P0 | Bootstrap / 启动 | 一键安装检查、启动、doctor、最小 smoke 脚本 | 新机器按文档可启动 Personal | DONE (bootstrap_personal.py --init/--doctor/--smoke + docs/ops/Personal-Bootstrap.md) |
| P0.4 | P0 | 公开数据初始化 | PBMC3K/public demo、可选 BM25/ParadeDB、最小数据集 | 不依赖私有数据也能跑通 demo | DONE (scripts/public_demo.py + public demo cases + PBMC3K workflow contract) |
| P0.5 | P0 | 插件模型配置 | 插件 manifest 支持独立 provider/model/api_key_ref；Literature RAG 与 Bio Agent 分开配置 | 两个插件可分别指向不同模型 API | DONE (PluginManifest/AgentManifest model_binding + two independent manifest bindings) |
| P0.6 | P0 | 插件审计验证 | 审计事件包含 plugin_id / run_id / model 摘要 / evidence_refs；插件不能绕过 | 两个插件运行均留下审计；不记录密钥 | DONE (PluginRunner audit_sink + plugin_audit_event; two-plugin test) |
| P0.7 | P0 | 干净机器 smoke | 从代码 clone 到启动并跑通一个 public case | 新机器不需要当前机器的本地文件 | DONE (clean_machine_smoke.py: clean export + bootstrap + public demo + Flask health) |
| P0.8 | P0 | Plugin Manifest / Registry | plugin_id、version、kind、capabilities、model_binding、data_scopes、health、audit 声明；支持 N 个插件注册/发现 | 至少注册两个真实插件 + 一个最小测试插件；不写死插件清单 | DONE (manifest fields + YAML/TOML declarations + dynamic discovery test) |
| P0.9 | P0 | Runtime Orchestrator / Invoker | 确定性 DAG/状态机、capability 路由、PluginInvocation/Result、超时和失败隔离 | DSH 关闭时编排和插件调用仍可运行 | DONE (services/runtime/orchestrator.py + deterministic DAG tests) |
| P0.10 | P0 | 跨插件 Evidence / Audit | 插件调用、模型元数据、证据引用、人工 gate 统一进入 Evidence / Audit | 插件 A -> B 调用有 correlation_id 和完整审计链 | DONE (orchestrator shared correlation + evidence_refs/model/human_gate audit metadata) |
| P0.11 | P0 | 多模型插件 smoke | Literature RAG 与 Bio Agent 使用不同的 model provider/API；第三个测试插件也独立绑定 | 两个/多个插件分别使用不同模型 API；不共享 key 和上下文 | DONE (plugin model_binding -> per-plugin ModelGateway + three-plugin isolation smoke) |
| P0.12 | P0 | 双层闭环协议 | TaskResult / attempt / Orchestrator 决策状态机；Agent bounded loop；跨 Agent delegation；异步 job 结果回传 | Agent 内环与 Orchestrator 全局环可分别测试；无隐藏 mesh | DONE (BoundedAgentLoop + decide_task + AsyncResultInbox) |
| P0.13 | P0 | 现有控制面复用 | rag_control / agent_tasks / scheduler / HITL / BioRun / audit 的复用清单和边界 | 不新增第二套 queue / gateway / ledger / audit | DONE (Control-Plane-Reuse.md + control_plane_reuse_check.py) |
| P0.14 | P0 | 任务类型与 worker 对齐 | 修复 accepted task types 与 worker 执行分支不一致；明确实现或移除未支持类型 | 每个 accepted type 都有实际执行路径或明确拒绝 | DONE (accepted: paper_analysis/code_rag/hypothesis_collect; literature_review/evidence_check rejected) |
| P0.15 | P0 | 审计 correlation 统一 | task_trace / audit_events / evidence ledger 统一 task_id / run_id / plugin_id / correlation_id | 插件 A -> B 调用能在同一链中定位全部事件 | DONE (fields added + plugin A->B offline smoke) |
| P0.16 | P0 | 术语修正 | scheduler design / client 注释从 DSH orchestration 改为 SciPal Orchestrator | 文档和代码注释不再把 DSH 写成运行时依赖 | DONE |
| P0.17 | P0 | Model Gateway | 本地模型 endpoint；所有模型调用经 Gateway；data classification / egress policy；失败 fail closed | 敏感数据无外部出口；插件不能绕过 Gateway | DONE (ModelGateway + production call sites + summary_llm refactor + plugin bypass guard) |
| P0.18 | P0 | Pseudonymization / 映射保险库 | per-study keyed pseudonym；真实 ID 映射受控；模型输入 allowlist 和脱敏 | 模型/日志/审计/前端无真实 sample ID 或映射表 | DONE (keyed pseudonymizer + vault + ModelGateway allowlist/chat_record) |
| P0.19 | P0 | Human adjudication | execution / validation / review / human_decision / approval 分离；human decision 记录 | AI 不能成为最终裁决；Personal self-approval 显式标记 | DONE (human decision record + explicit personal_self_approval marker; human gate preserved) |
| P0.20 | P0 | 模型边界测试 | 外发拦截、脱敏、pseudonym、无本地模型 fail closed、审计最小化 | 所有硬约束测试通过；无原始 prompt / key | DONE (egress/redaction/pseudonym/fail-closed/audit-minimization tests) |
| P0.21 | P0 | effect_class 声明 | ToolContract / PluginManifest 增加 effect_class、幂等、receipt、cancel、compensation 字段 | 每个 action 可判定副作用类型和重试策略 | DONE (ToolContract/AgentManifest/PluginManifest + action inventory) |
| P0.22 | P0 | Operation / 幂等存储 | 持久化 runtime_operations / attempts / receipts；idempotency_key 唯一约束 | worker 重启后可找到旧 Operation；不重复副作用 | DONE (HPC + site bridge/retry/API + attempt/receipt persistence + retry smoke) |
| P0.23 | P0 | worker retry 分类 | 按 transient / permanent / unknown_outcome / conflict 分类；unknown 不自动 retry | 不再所有异常统一重试；unknown 先对账 | DONE (classification + HPC/site retry consumer; unknown no auto retry) |
| P1.1 | P1 | Personal self-approval | 明确 owner 可自批的动作、标记方式、审计字段；Agent 不可自批 | 本地研究审批有显式 `personal_self_approval` 标记 | DONE (allowlist + marker/audit event + agent rejection) |
| P1.2 | P1 | DSH 插件闭环 | 用 DSH 改一个真实小工具或巡检器规则：patch / tests / candidate release | 一次真实 Personal 插件闭环可复现 | DONE (check_plugins manifest declaration rule + candidate record) |
| P1.3 | P1 | 数据与备份 | Personal 数据库/工作区备份、恢复和配置备份流程 | 可恢复；恢复后证据/审计不变 | DONE (PostgreSQL pg_dump/encrypted backup + pg_restore drill + config backup + audit/evidence digest check) |
| P2.1 | P2 | 索引新鲜度 | code index 的 revalidation / forced reindex 策略 | 不改 created_at 也能明确“已验证/过期” | DONE (code_revalidations + code_freshness.py; explicit fresh/stale/unverified) |
| P2.2 | P2 | Personal UI 文案 | `Personal Owner / Maintainer` 身份与 Code Workbench 说明 | Personal 用户看得懂自己是 owner，不误认企业角色 | DONE (index/login/code Personal Owner / Maintainer copy) |
| P2.3 | P2 | 运行手册 | 启动、升级、回退、模型/插件配置、常见故障 | 一个超级个体可以自助维护 | DONE (docs/ops/Personal-Runbook.md) |
| P2.4 | P2 | baseline tag | 达到条件后打 Personal baseline tag | tag 可复现、可迁移、可后续 fork Enterprise | DONE (tag `personal-baseline-2026-12-18` -> `7fcb834e`; release note added) |

> `DONE` 表示 baseline 设计范围（模块/协议/离线验证/文档）完成；不代表所有模块都已接入生产调用路径。实际接线差异见 [Personal Baseline Completion Review](../audits/Personal-Baseline-Completion-Review.md)。

---

## 3. 实施顺序

```text
第一阶段：P0
  P0.1 可搬迁审计
    -> P0.2 配置模板
    -> P0.3 Bootstrap / 启动
    -> P0.4 公开数据初始化
    -> P0.5 插件模型配置
    -> P0.6 插件审计验证
    -> P0.7 干净机器 smoke
    -> P0.8 Plugin Manifest / Registry
    -> P0.9 Runtime Orchestrator / Invoker
    -> P0.10 跨插件 Evidence / Audit
    -> P0.11 多模型插件 smoke
    -> P0.12 双层闭环协议
    -> P0.13 现有控制面复用
    -> P0.14 任务类型与 worker 对齐
    -> P0.15 审计 correlation 统一
    -> P0.16 术语修正
    -> P0.17 Model Gateway
    -> P0.18 Pseudonymization / 映射保险库
    -> P0.19 Human adjudication
    -> P0.20 模型边界测试
    -> P0.21 effect_class 声明
    -> P0.22 Operation / 幂等存储
    -> P0.23 worker retry 分类

第二阶段：P1
  P1.1 Personal self-approval
  P1.2 DSH 插件闭环
  P1.3 备份恢复

第三阶段：P2
  P2.1 索引新鲜度
  P2.2 Personal UI 文案
  P2.3 运行手册
  P2.4 baseline tag
```

---

## 4. Personal 完成定义

满足以下条件，Personal 才算一个可迁移 baseline：

```text
在干净机器上：
  clone 后可以启动；
  不依赖当前机器的 G:\ 路径、密钥和未跟踪文件；
  可以运行一个公开数据 demo；
  可以读取 literature RAG 和 bio agent 两个首批插件；
  可以再注册/调用第三个最小测试插件，证明插件数量不是写死的；
  两个/多个插件可以使用不同的模型 API；
  所有插件动作都进入同一条审计链；
  Agent 在单任务内闭环并返回 TaskResult；
  Orchestrator 拥有全局 Task DAG、retry、join、human gate；
  跨 Agent 委派和长任务回传有明确状态；
  rag_control / agent_tasks / scheduler / HITL / BioRun / audit 已复用，无重复基础设施；
  accepted task types 与 worker 执行路径一致；
  task_trace / audit / evidence 使用统一 correlation；
  默认模型在本地/受控环境，敏感数据不进入外部模型；
  模型输入无真实标识符；样品/分组名为 keyed pseudonym；
  映射表不进入模型、日志、审计和普通前端；
  所有模型调用经 Model Gateway，无插件绕过；
  AI 只提供辅助分析，human 记录最终裁决；
  execution / validation / review / human_decision / approval 状态分离；
  Operation 级幂等；effect_class 已声明；
  Operation / receipt 持久化，不依赖内存幂等；
  worker 按错误类型重试；unknown outcome 不自动 retry；
  DSH 不在时运行时仍可工作；
  DSH 可用时能完成一次工具/规则修改；
  报告、证据、审批、备份均可追溯；
  Personal owner 的自批有明确标记，Agent 不能自批。
```

满足后：

```text
打 Personal baseline tag
  -> 推送 Personal 仓库
  -> 再按 E0 流程从 baseline 导入 scipal-enterprise
```

---

## 5. 明确不做

```text
不开发 Enterprise SSO / 多租户 / 复杂 RBAC
不实现 maker-checker / 企业发布委员会
不创建或导入 Enterprise 代码，直到 Personal baseline 稳定
不把 DSH 放进运行时
不把 DSH 写成 runtime orchestrator
不新建第二套 task queue / RAG gateway / evidence ledger / audit chain
不要求 Literature RAG 和 Bio Agent 共用一个模型 API
不假设插件只有 Literature RAG / Bio Agent 两个
不让任何插件绕过审计链
不把原始敏感数据发给外部模型或大模型
不把普通 hash 当成匿名化
不让 Agent 自批、自签或宣布科学有效性
不让 worker 把所有异常统一 retry
不把 Task 当作副作用幂等单元
```

---

## 6. 一句话

```text
个人版的目标不是“缩小版企业平台”，
而是“一个能长期自己维护、自己扩展、自己审计的超级个体工作台”。
```
