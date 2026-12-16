# SciPal 前端架构设计与计划表

> 日期：2026-12-17  
> 状态：design / planning，未实现  
> 范围：Personal / Solo 前端；Enterprise 前端未来在独立仓库/独立应用中实现  
> 关联：
> - [Personal Edition 打磨计划表](2026-12-17-personal-edition-baseline-plan.md)
> - [08 开发者、维护者与 Agent 代码权限设计](bio-agent/08-developer-maintainer-and-agent-code-permission-design.md)

---

## 0. 定位

SciPal 前端不是“把 API 返回结果画成表格”，也不是再写一个 DSH。

它是：

```text
一个薄的、强展示的控制面：
  Research / Protocol / WorkPackage / Task
  Orchestrator 的全局状态
  Agent 的任务内执行
  Plugin / Model / RAG 调用
  Evidence / Audit 关联
  Human Gate
```

前端应该保持薄客户端，但读模型、状态可视化、控制入口和上下文展示要厚。

```text
前端负责：
  展示、筛选、定位、发起动作、收集人工决定

后端负责：
  Orchestrator 状态机
  Plugin Registry / Invoker
  Model Gateway
  Evidence / Audit
  Policy / 权限
  结果与失败判定
```

---

## 1. 当前前线评估

### 1.1 已有基础

当前前端使用：

```text
Vue 3
TypeScript
Vite
Vue Router
Pinia
fixture / fetch API 客户端
```

已有页面覆盖：

```text
Literature：PaperList / PaperDetail / Search / Qa / Review
Bio：BioCaseList / BioCaseCockpit / BioPlan / BioRun / BioReport
     BioSites / BioPlatform / BioIncident / BioCodeWorkbench
Audit：Audit
Human：Hitl
```

这些页面可以作为现有功能的基础，不需要全部重写。

### 1.2 当前缺口

```text
1. 顶层导航是功能区，不是“研究任务 / 运行时 / 证据 / 审计”对象导航。
2. 没有 Orchestrator / StudyExecutionGraph / Task DAG 视图。
3. 没有 Task / Attempt / Agent loop / Plugin call / Model call 的逐层下钻。
4. 没有 Plugin Registry / capability / model binding / provider health 控制台。
5. 没有按 correlation_id 串起的完整 Audit / Evidence Timeline。
6. HITL 目前更像审批列表，缺少上下文、风险、证据、diff 和后果展示。
7. RAG control、agent_tasks、bio runtime 等能力较多，但前端只覆盖了部分 API。
8. 运行时状态主要依赖静态刷新，没有事件流/SSE/polling 的统一策略。
9. 角色边界只是后端问题；Personal 的 owner 视图和未来的 Enterprise 角色视图没有前端架构层。
10. 共享组件少，页面容易各自拼表格/JSON/文本。
```

结论：

```text
这不是“前端代码量太少”，而是“前端没有形成控制面架构”。
```

---

## 2. 前端产品形态

### 2.1 Personal 前端

面向一个超级个体、独立研究者、生信/算法开发者：

```text
单一人 owner
可以持有多个角色
可以使用 DSH/Code Workbench
默认简单，不强制 SSO/组织/角色分离
```

Personal 导航建议：

```text
Research
Runtime
Evidence
Audit
Plugins
Maintainer
```

Personal owner 可以看到全部模块。

### 2.2 Enterprise 前端

Enterprise 前端不在 Personal 前端里加 `if enterprise`：

```text
独立仓库/独立前端应用
SSO/组织/租户/角色
医生、PI、生信执行、运营、维护者、审批人、审计员各有自己的 shell
Code/DSH 仅维护者可见
```

Enterprise 前端后续在 `scipal-enterprise` 仓库单独开发，复用设计原则和 API 协议，不复用 Personal 的单一 owner 假设。

---

## 3. 目标信息架构

### 3.1 顶层模块

```text
Research
  Protocol / Review / Consensus
  WorkPackage / Task DAG
  Case / Report

Runtime
  Orchestrator overview
  Task queue / attempts
  Agent loop
  Plugin calls
  Model calls
  Human waiting

Evidence
  EvidenceRef / Claim
  Review / Arbitration
  Artifacts
  Correlation timeline

Audit
  Audit events
  Task trace
  Human actions
  Export / verify

Plugins
  Plugin Registry / manifest
  Capabilities / scopes
  Model bindings
  Provider health
  RAG control plans / ledger

Maintainer
  Code Workspace
  DSH
  Contracts / Releases
  Schema / migrations
```

### 3.2 对象导航而不是模块导航

用户可以从任何一个对象跳到相关对象：

```text
Case
  -> Protocol
    -> WorkPackage
      -> Task
        -> Attempt
          -> Plugin Invocation
            -> Model call
            -> Tool call
            -> EvidenceRef
            -> Human decision
            -> Audit event
```

每个页面都应提供：

```text
对象 ID
状态
父子关系
关联 run / task / correlation
证据与审计链接
下一步可行动作
```

---

## 4. 核心页面设计

### 4.1 Research Cockpit

展示：

```text
Protocol 版本
Review / Consensus 状态
WorkPackage
Task DAG / 依赖
已批准的 ToolContract / ToolRelease
Case 当前阶段
```

不是把所有 JSON 展开，而是通过卡片、状态、时间线和下钻展示。

### 4.2 Runtime Overview

展示：

```text
active tasks
queued tasks
running attempts
waiting_human
failed / retry
plugin / provider health
active incidents
```

按：

```text
Case
WorkPackage
Agent plugin
状态
时间
```

分组/筛选。

### 4.3 Task DAG / Workflow View

展示：

```text
WorkPackage
Task nodes
depends_on edges
join_policy
task status
attempt count
blocked reason
human gate
```

节点点击后进入 Task Detail。

### 4.4 Task Detail / Attempt / Agent Loop

展示：

```text
task_id / run_id / attempt_id
assigned plugin / agent
status
depends_on / downstream tasks
Agent 内部步骤
tool calls
model provider / model id（不显示 key）
evidence / artifacts
checkpoint
incident / repair
retry history
parent / child task
```

Agent 内部循环不隐藏失败：

```text
prepare
act
observe
retry
result
```

每一步可见。

### 4.5 Plugin / Model Console

展示：

```text
Plugin Registry
  plugin_id / version / kind
  capabilities
  input/output schema
  model_binding
  data_scopes
  health
  quota
  last invocation

Model Binding
  provider / model / context window
  API key ref（只显示配置状态，不显示值）
  provider health
  model_location: local / controlled / external（external 仅限批准的非敏感场景）
  data_classification / egress policy
```

该页面在 Personal 对 owner 可见；Enterprise 只对维护者可见。

### 4.6 Audit / Evidence Explorer

关键能力：

```text
按 case / task / run / plugin / correlation_id 查询
Timeline 视图
父子事件关系
Agent 事件 + Orchestrator 事件 + Human 事件
EvidenceRef / Claim / Artifact
人工决定与审计事件
外部构建编排（DSH）run_id 到 CodeDerivation / PR / ToolRelease 的映射（维护者视图）
```

当前运行时没有外部 Agent Orchestrator。DSH 或类似 DSH 属于构建时 coding orchestrator，不是 runtime orchestrator，也不进入 runtime task/audit 事实：

```text
DSH / external coding agent
  -> CodeWorkspace / patch / tests / CodeDerivation
  -> human review / CI
  -> ToolContract / ToolRelease
  -> 成为运行时可用插件

外部 coding orchestrator trace
  只能作为候选构建 trace；
  不能冒充 runtime task / evidence / audit fact。
```

如果未来接入外部 runtime agent orchestrator，再单独定义 external run mapping、idempotency、side-effect 和审计接入；不属于当前 Personal baseline。

### 4.7 Human Gate / Approval Workbench

审批页不能只显示“通过/拒绝”。

必须展示：

```text
在批准什么：Contract / Release / Report / Task / Arbitration
风险和限制
证据和引用
代码 diff / 测试 / SBOM
谁提出、谁执行
批准后果
拒绝后果
历史 review / 当前状态
```

动作必须走后端 human gate；前端只是入口。

必须区分：

```text
execution_status
validation_status
review_status
human_decision
approval_status
```

AI 输出是候选分析/资料，不是最终裁决；页面必须显示“human decision”入口、理由和证据。Personal owner 的 self-approval 要显式标记；Enterprise 显示 maker-checker 角色要求。

### 4.8 Operations

```text
Readiness / blockers
Site / worker / provider health
Incident / repair
Backup / restore / migration status
```

### 4.9 Maintainer

Personal owner 可见；Enterprise 仅维护者可见：

```text
Code Workspace
DSH
ToolContract / ToolRelease candidate
diff / tests / SBOM
migration / release / rollback
```

---

## 5. 前端软件架构

### 5.1 分层

```text
App Shell
  -> Route / Domain Module
    -> View / Page
      -> Feature Component
        -> Shared UI Component
          -> API Client / Read Model
            -> SSE / polling / query cache
```

### 5.2 目录建议

```text
web/src/
  api/
    client.ts
    generated.ts
    runtime.ts
    plugins.ts
    audit.ts
    bio.ts
    ragControl.ts
  components/
    layout/
    task/
    timeline/
    evidence/
    approval/
    plugin/
    trace/
    common/
  views/
    research/
    runtime/
    evidence/
    audit/
    plugins/
    operations/
    maintainer/
  stores/
  router/
  styles/
```

### 5.3 技术选择

Personal 继续使用：

```text
Vue 3 + TypeScript + Vite + Vue Router + Pinia
```

建议增加：

```text
typed read-model API client
统一 query cache / refetch
SSE 或 polling 的统一策略
TaskGraph 组件（优先 SVG 自定义 / 轻量 Vue 图实现）
共享状态、错误、空态、加载态组件
```

不引入重型企业框架作为 Personal 前提。

### 5.4 后端读模型契约

前端不自己拼十几个 API 算状态。需要后端提供：

```text
GET /api/runtime/overview
GET /api/runtime/tasks/:task_id
GET /api/runtime/tasks/:task_id/attempts
GET /api/runtime/tasks/:task_id/timeline
GET /api/plugins
GET /api/plugins/:plugin_id
GET /api/audit/correlations/:correlation_id
GET /api/audit/tasks/:task_id
GET /api/rag-control/...
```

这些 read model 可以由现有 `agent_tasks` / `rag_control` / `audit_events` / `evidence` 聚合而来，不需要新的业务状态源。

### 5.5 实时更新

```text
短任务：请求 + polling
长任务：SSE / WebSocket
状态流：task / attempt / plugin / human gate
降级：SSE 不可用时自动 polling
```

前端不能因为实时流断开就显示旧状态为“仍在运行”。

### 5.6 安全与权限

```text
前端不判断权限为最终事实
服务端仍必须做角色/capability/scope 校验
不展示 API key / token / 敏感数据
显示脱敏后的 provider / model / key 配置状态
显示 data classification 和 model location（local/controlled/external）
不展示原始 prompt / PHI / 真实 sample ID / mapping table
不把 AI 候选结论显示成已批准结论
审批、关闭、发布等动作走后端 human gate
```

---

## 6. 计划表

| ID | 优先级 | 工作流 | 交付物 | 验收标准 | 状态 |
|---|---|---|---|---|---|
| F0.1 | P0 | 前端架构盘点 | 当前 route / view / API / component 的复用清单与缺口 | 能明确哪些页面保留、哪些迁移、哪些新建 | PENDING |
| F0.2 | P0 | 信息架构 | Personal 顶层导航：Research / Runtime / Evidence / Audit / Plugins / Maintainer | 导航按对象而不是 API 模块组织 | PENDING |
| F0.3 | P0 | 读模型契约 | Runtime overview / task detail / attempts / timeline / plugins / correlation API | 前端不拼 N 个原始 API 计算全局状态 | PENDING |
| F0.4 | P0 | 共享 UI 基础 | StatusBadge / TaskGraph / Timeline / EvidenceCard / ApprovalPanel / TraceViewer | 页面不重复拼同一套展示 | PENDING |
| F0.5 | P0 | 模型/裁决语义 UI | 显示 data classification / model location / egress policy；分离 execution / validation / review / human decision | 无原始 prompt / PHI；AI 不显示成已批准 | PENDING |
| F1.1 | P0 | App Shell | Personal shell、workspace、导航、错误/空态、加载态 | 一个 owner 可以按工具链导航 | PENDING |
| F1.2 | P0 | API 客户端 | typed read model、错误处理、CSRF、SSE/polling 策略 | 页面不再散落 fetch/解析 | PENDING |
| F1.3 | P0 | 现有页面迁移 | 保留 Paper/Search/Qa/Review/Audit/Bio 等页面；补新入口 | 原有功能不回归 | PENDING |
| F2.1 | P0 | Runtime Overview | 任务/attempt/HITL/失败/插件健康总览 | 能回答“现在系统在做什么” | PENDING |
| F2.2 | P0 | Task DAG | WorkPackage / Task / depends_on / join / blocked 视图 | 从 Protocol 到任务依赖可下钻 | PENDING |
| F2.3 | P0 | Task Detail | Task 内部 loop、plugin call、model call、evidence、incident、retry | 一次任务能完整追踪 | PENDING |
| F2.4 | P0 | Human Gate | 审批上下文、风险、证据、diff、后果、历史 | 审批页不是简单按钮 | PENDING |
| F3.1 | P0 | Plugin / Model Console | Registry / manifest / capability / binding / health | 能查看插件及模型配置但不显示密钥 | PENDING |
| F3.2 | P0 | Audit / Evidence Explorer | correlation timeline、evidence / claim / artifact、人工事件 | 能按 correlation_id 追踪完整链 | PENDING |
| F3.3 | P2 | 构建编排映射（可选） | DSH / coding orchestrator run 与 CodeDerivation / PR / ToolRelease 关联（维护者视图） | 外部构建 trace 不冒充 runtime audit fact | PENDING |
| F4.1 | P1 | Research Cockpit | Protocol / review / WorkPackage / Task DAG / Report | 研究流程可端到端查看 | PENDING |
| F4.2 | P1 | Operations | readiness / sites / incidents / backup / migration | 运营状态可见且可定位 | PENDING |
| F5.1 | P1 | 实时事件 | SSE / polling、断线恢复、状态刷新 | 长任务状态不靠手动刷新 | PENDING |
| F5.2 | P2 | 设计系统 | tokens、排版、颜色、错误/空态、可访问性 | 所有 Personal 页面一致 | PENDING |
| F5.3 | P2 | 测试与 E2E | component / route / API 契约 / E2E smoke | 关键路径有自动化测试 | PENDING |
| F5.4 | P2 | Personal baseline | 前端可迁移、可启动、可登录、可跑主链 | Personal baseline gate 通过 | PENDING |

---

## 7. 实施顺序

```text
第一阶段：先让状态可见
  F0.1 架构盘点
  F0.2 信息架构
  F0.3 读模型契约
  F0.4 共享 UI 基础
  F0.5 模型/裁决语义 UI
  F1.1 App Shell
  F1.2 API/读模型/client

第二阶段：Runtime + Audit 两个核心台
  F2.1 Runtime Overview
  F2.2 Task DAG
  F2.3 Task Detail
  F2.4 Human Gate
  F3.1 Plugin / Model Console
  F3.2 Audit / Evidence Explorer

第三阶段：补完研究/运营/维护与迁移
  F3.3 构建编排映射（可选）
  F4.1 Research Cockpit
  F4.2 Operations
  F1.3 现有页面迁移
  F5.1 实时事件
  F5.2 设计系统
  F5.3 测试与 E2E
  F5.4 Personal baseline
```

---

## 8. 明确不做

```text
不在前端实现 Orchestrator 状态机
不在前端实现审计验证或权限系统
不在前端实现模型调用/密钥解析
不在 Personal 前端加入 enterprise_mode 分支
不在 Personal 阶段引入重型企业级 UI 平台
不继续用纯 JSON dump 作为主要页面
不展示原始 prompt / PHI / 真实 sample ID
不把 AI 候选分析显示成最终批准结论
```

---

## 9. 一句话

```text
SciPal 前端不是“薄 API 展示器”，
而是一个薄的、强展示、可审计的控制面：
让 Orchestrator、Agent、Plugin、Model、Evidence、Audit 和 Human Gate
在一个可下钻的界面里连起来。
```
