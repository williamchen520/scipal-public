# SciPal Personal Edition 打磨计划表

> 日期：2026-12-17  
> 状态：planning / 未实现  
> 范围：Personal / Solo 版本；Enterprise 版本暂不开发  
> 前置约定：Personal 仓库继续使用当前 `sci-pal`；`scipal-enterprise` 保持空仓库，待 Personal baseline 稳定后再导入。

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
| P0.1 | P0 | 可搬迁审计 | 列出所有硬编码路径、外部目录、env、数据、模型和本地服务依赖 | 每一项有替代配置或明确说明 | PENDING |
| P0.2 | P0 | 配置模板 | `.env.example`、路径配置、模型/插件配置说明 | 不把密钥写进仓库；新机器可生成配置 | PENDING |
| P0.3 | P0 | Bootstrap / 启动 | 一键安装检查、启动、doctor、最小 smoke 脚本 | 新机器按文档可启动 Personal | PENDING |
| P0.4 | P0 | 公开数据初始化 | PBMC3K/public demo、可选 BM25/ParadeDB、最小数据集 | 不依赖私有数据也能跑通 demo | PENDING |
| P0.5 | P0 | 插件模型配置 | 插件 manifest 支持独立 provider/model/api_key_ref；Literature RAG 与 Bio Agent 分开配置 | 两个插件可分别指向不同模型 API | PENDING |
| P0.6 | P0 | 插件审计验证 | 审计事件包含 plugin_id / run_id / model 摘要 / evidence_refs；插件不能绕过 | 两个插件运行均留下审计；不记录密钥 | PENDING |
| P0.7 | P0 | 干净机器 smoke | 从代码 clone 到启动并跑通一个 public case | 新机器不需要当前机器的本地文件 | PENDING |
| P0.8 | P0 | Plugin Manifest / Registry | plugin_id、version、kind、capabilities、model_binding、data_scopes、health、audit 声明；支持 N 个插件注册/发现 | 至少注册两个真实插件 + 一个最小测试插件；不写死插件清单 | PENDING |
| P0.9 | P0 | Runtime Orchestrator / Invoker | 确定性 DAG/状态机、capability 路由、PluginInvocation/Result、超时和失败隔离 | DSH 关闭时编排和插件调用仍可运行 | PENDING |
| P0.10 | P0 | 跨插件 Evidence / Audit | 插件调用、模型元数据、证据引用、人工 gate 统一进入 Evidence / Audit | 插件 A -> B 调用有 correlation_id 和完整审计链 | PENDING |
| P0.11 | P0 | 多模型插件 smoke | Literature RAG 与 Bio Agent 使用不同的 model provider/API；第三个测试插件也独立绑定 | 两个/多个插件分别使用不同模型 API；不共享 key 和上下文 | PENDING |
| P0.12 | P0 | 双层闭环协议 | TaskResult / attempt / Orchestrator 决策状态机；Agent bounded loop；跨 Agent delegation；异步 job 结果回传 | Agent 内环与 Orchestrator 全局环可分别测试；无隐藏 mesh | PENDING |
| P1.1 | P1 | Personal self-approval | 明确 owner 可自批的动作、标记方式、审计字段；Agent 不可自批 | 本地研究审批有显式 `personal_self_approval` 标记 | PENDING |
| P1.2 | P1 | DSH 插件闭环 | 用 DSH 改一个真实小工具或巡检器规则：patch / tests / candidate release | 一次真实 Personal 插件闭环可复现 | PENDING |
| P1.3 | P1 | 数据与备份 | Personal 数据库/工作区备份、恢复和配置备份流程 | 可恢复；恢复后证据/审计不变 | PENDING |
| P2.1 | P2 | 索引新鲜度 | code index 的 revalidation / forced reindex 策略 | 不改 created_at 也能明确“已验证/过期” | PENDING |
| P2.2 | P2 | Personal UI 文案 | `Personal Owner / Maintainer` 身份与 Code Workbench 说明 | Personal 用户看得懂自己是 owner，不误认企业角色 | PENDING |
| P2.3 | P2 | 运行手册 | 启动、升级、回退、模型/插件配置、常见故障 | 一个超级个体可以自助维护 | PENDING |
| P2.4 | P2 | baseline tag | 达到条件后打 Personal baseline tag | tag 可复现、可迁移、可后续 fork Enterprise | PENDING |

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
不要求 Literature RAG 和 Bio Agent 共用一个模型 API
不假设插件只有 Literature RAG / Bio Agent 两个
不让任何插件绕过审计链
```

---

## 6. 一句话

```text
个人版的目标不是“缩小版企业平台”，
而是“一个能长期自己维护、自己扩展、自己审计的超级个体工作台”。
```
