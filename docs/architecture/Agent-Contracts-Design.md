# AgentManifest / AgentResult / ArbitrationIntake 契约设计

> 状态：设计基线；C1–C4 已实现并接入（见 §8）。
> 基线：`dev@c2b5dbc2`
> 前置：仲裁独立化 A–D、Harness H1–H4
> 原则：Agent 可独立生长；结果可进仲裁；仲裁不依赖 Agent。

## 1. 三个决定

```text
D1 Agent 必须可插件化扩展
D2 扩展 Agent 的结果必须可进入仲裁
D3 仲裁只接受规范化结果，不接受 Agent 直接写表
```

对应三份契约：

```text
AgentManifest        Agent 是什么、能做什么、能调什么
AgentResult          Agent 这次产出了什么
ArbitrationIntake   结果如何进入仲裁
```

## 2. 总体边界

```text
Agent 拥有：
  执行方式
  内部状态
  优化算法
  引擎
  AI 调用

SciPal 拥有：
  manifest 校验
  result schema 校验
  evidence/artifact 引用
  audit
  arbitration intake

Arbitration 拥有：
  case
  positions
  decision
```

禁止：

```text
Arbitration import Agent
Agent 直接写 arbitration.cases/events
AgentResult 塞任意 JSON 绕过 schema
所有 Agent 共用一张内部状态表
```

## 3. AgentManifest

### 3.1 目标

描述一个可插拔 Agent，而不是描述一次运行。

### 3.2 字段

```yaml
agent_id: bio_runner
version: 0.1.0
kind: analysis          # analysis | search | transform | render
description: single-cell clustering and QC

input_schema: {...}
output_schema: {...}
state_schema: {...}

engine_ref: nextflow:scrnaseq@1.0
execution_adapter: nextflow   # local | nextflow | tes | python

arbitration_policy:
  intake: on_conflict          # always | on_conflict | manual
  subject_type: run            # run | artifact | claim
  default_stance: supports     # supports | opposes | neutral
  feedback: bounded            # none | advisory | bounded | human_required

adjustable_parameters:
  - name: clustering.resolution
    type: number
    min: 0.2
    max: 2.0
    step: 0.1
    default: 0.8
    target_step: clustering

permissions:
  data_class: raw
  network: false
  cloud: false

effect_class: read_only            # read_only | idempotent_write | external_side_effect | irreversible | unknown
idempotency_support: none          # none | keyed | provider | unknown
idempotency_key_required: false
receipt_schema: {}
cancel_semantics: unsupported      # unsupported | best_effort | supported | unknown
compensation_supported: false
external_operation_id_field: ""
```

### 3.3 字段说明

| 字段 | 作用 |
|---|---|
| `agent_id` | 稳定 ID，全局唯一 |
| `version` | semver，结果必须记录 |
| `kind` | 能力类型 |
| `input_schema` | 入参契约 |
| `output_schema` | `AgentResult.actual` 契约 |
| `state_schema` | Agent 自有状态契约（不存 SciPal） |
| `engine_ref` | 引擎/镜像/流程版本 |
| `execution_adapter` | 执行适配器 |
| `arbitration_policy` | 结果是否/何时进仲裁 |
| `adjustable_parameters` | 可被反馈调整的参数 |
| `permissions` | 数据分级、网络、云 |
| `effect_class` | 副作用分类；legacy 默认 `unknown` |
| `idempotency_support` | 是否支持幂等，以及由 SciPal key 还是 provider 提供 |
| `idempotency_key_required` | 执行前是否必须提供幂等键 |
| `receipt_schema` | 外部执行回执的 schema |
| `cancel_semantics` | 取消是否支持以及支持程度 |
| `compensation_supported` | 是否声明可补偿动作 |
| `external_operation_id_field` | 外部系统返回的操作 ID 字段 |

### 3.4 校验

```text
*_schema 必须是 JSON Schema object
agent_id 符合 [a-z][a-z0-9_.-]{1,80}
version 必须 semver
execution_adapter 必须已注册
engine_ref 必须可解析
adjustable_parameters 必须有 bounds/default/target_step
arbitration_policy.subject_type 必须是 run/artifact/claim
```

### 3.5 与现有注册表的关系

```text
运行时：services/plugins 的 manifest 增加 agent 段
治理：docs/capabilities/manifest.yaml 增加 runtime_plugin 绑定
```

约束：

```text
同一个 agent 不能只登记一处
agent_id <-> capability_id 必须可追溯
```

## 4. AgentResult

### 4.1 目标

描述一次 Agent 执行的可审计结果，不暴露 Agent 内部状态。

### 4.2 字段

```python
@dataclass(frozen=True)
class AgentResult:
    result_id: str
    run_id: str
    agent_id: str
    agent_version: str
    manifest_hash: str
    subject_ref: SubjectRef
    status: str                       # completed | failed | cancelled
    actual: dict[str, Any]
    evidence_refs: tuple[EvidenceRef, ...]
    artifact_refs: tuple[ArtifactRef, ...]
    metrics: dict[str, Any]
    trace_ref: str
    error: str
    idempotency_key: str
    started_at: str
    finished_at: str
```

### 4.3 SubjectRef

```python
@dataclass(frozen=True)
class SubjectRef:
    subject_type: str                 # run | artifact | claim
    subject_id: str
    workspace_id: str
```

### 4.4 ArtifactRef

```python
@dataclass(frozen=True)
class ArtifactRef:
    artifact_id: str
    sha256: str
    media_type: str
    role: str                         # input | output | chart | table
```

### 4.5 约束

```text
actual 必须符合 manifest.output_schema
evidence_refs 使用 EvidenceRef：
  literature / code / computed
artifact 只传引用，不内联二进制
trace 只传 trace_ref，不传原始敏感数据
status != completed 不进入仲裁
manifest_hash 必须与登记版本一致
```

### 4.6 不放进 AgentResult 的东西

```text
Agent 内部 prompt
Agent 私有缓存
Agent 私有数据库连接
Agent 内部优化中间态
```

这些留在 Agent 自己的 state/engine 中，最多通过 `state_schema` 暴露摘要。

## 5. ArbitrationIntake

### 5.1 目标

把规范化 `AgentResult` 转成 `ArbitrationCase`，不把 Agent 语义塞进仲裁核心。

### 5.2 接口

```python
class ArbitrationIntake:
    def submit(
        self,
        result: AgentResult,
        *,
        actor: str = "agent",
        force: bool = False,
    ) -> IntakeOutcome: ...
```

```python
@dataclass(frozen=True)
class IntakeOutcome:
    accepted: bool
    case_id: str
    decision: ArbitrationDecision | None
    reason: str
```

### 5.3 步骤

```text
1. 读取 AgentManifest
2. 校验 manifest_hash / agent_version
3. 校验 AgentResult schema
4. status != completed -> 拒绝
5. 检查 data_class / permissions
6. 按 arbitration_policy 决定是否进入
7. 构建 SubjectRef
8. 将 evidence_refs 映射为 EvidencePosition
9. 调用 ArbitrationPort.open/evaluate
10. 返回 IntakeOutcome
```

### 5.4 位置映射

```text
每条 EvidenceRef -> 一个 EvidencePosition
agent_id = result.agent_id
stance = policy.default_stance 或 result 显式 stance
evidence_refs = (ref,)
rationale = result.actual 的摘要
confidence = result 可选
```

约束：

```text
没有 evidence_refs 的结果默认不进仲裁
除非 manifest 明确允许 assertion-only
```

### 5.5 Intake 策略

| 策略 | 行为 |
|---|---|
| `always` | 每个 completed result 都进 |
| `on_conflict` | 只在与已有证据冲突时进 |
| `manual` | 只有人显式提交才进 |

默认：

```text
on_conflict
```

理由：

```text
避免所有探索性运行污染仲裁
```

### 5.6 代码位置

```text
services/agents/intake.py
  可以 import services.arbitration.contracts
  不修改仲裁核心

services/arbitration/
  不得 import services.agents
```

这是单向依赖：

```text
Agent/Intake -> Arbitration contracts
Arbitration -X-> Agent
```

## 6. Feedback（下一层）

Intake 先返回 decision；feedback 是后续层：

```text
ArbitrationDecision
  -> ArbitrationFeedback
       target_agent_id
       target_step
       parameter
       current / suggested
       bounds
       reason
       evidence_refs
       requires_human
  -> FeedbackRouter
       -> Agent FeedbackHandler
            -> new AgentResult
                 -> ArbitrationIntake
```

控制：

```text
max_iterations
convergence_rule
bounds
human_required
no self-approval
```

## 7. 两个示例

### 生信

```yaml
agent_id: bio_runner
execution_adapter: nextflow
arbitration_policy:
  intake: on_conflict
  subject_type: run
adjustable_parameters:
  - name: clustering.resolution
    min: 0.2
    max: 2.0
    default: 0.8
    target_step: clustering
```

```text
AgentResult:
  subject_ref: run_001
  actual: {clusters: 18, resolution: 0.8}
  evidence_refs: [computed mapping_rate]
```

### Excel

```yaml
agent_id: excel_agent
execution_adapter: local
arbitration_policy:
  intake: manual
  subject_type: artifact
adjustable_parameters:
  - name: chart.format
    type: enum
    values: [bar, horizontal_bar, line]
    target_step: chart_render
```

```text
AgentResult:
  subject_ref: artifact_123
  actual: {chart_type: bar, format: default}
  artifact_refs: [chart_png]
```

## 8. 分阶段

### C0 契约（本文件）

```text
AgentManifest
AgentResult
ArbitrationIntake
不写代码
```

### C1 校验与注册

```text
manifest schema
result schema
capability binding
```

状态：**C1a DONE #1378 / C1b DONE #1379**。

### C2 Intake

```text
run/artifact adapter
claim adapter 复用
on_conflict 策略
```

状态：**C2 DONE #1380**（AgentRegistry + fake agent 闭环）。

### C3 假 Agent 闭环

```text
fake agent -> result -> intake -> decision
```

状态：**C3 DONE #1381**（ArbitrationFeedback + FeedbackRouter）。

### C4 真实 Agent

```text
bio 或 excel
feedback
```

状态：**C4 DONE #1382**（reference clustering resolution vertical）。

## 9. 验收

```text
新增 Agent 只加 manifest/adapter，不改仲裁核心
AgentResult schema 校验失败时拒绝
completed result 可进入 run/artifact case
claim result 仍走 claim adapter
failed result 不进入仲裁
没有 evidence 的结果默认不进
Intake 不直接写 arbitration 表
Arbitration 不 import Agent
```

## 10. 待确认

```text
1. 生产 AgentRun 存哪：experiment_runs / harness.runs / 新 agent_runs
2. 默认 intake 策略是否 on_conflict
3. assertion-only result 是否允许进入
4. trace_ref 存 artifact 还是 harness.trace_events
5. feedback 是否强制 human_required
```

默认建议：

```text
生产 AgentRun 先走 experiment_runs 适配
intake 默认 on_conflict
assertion-only 默认禁止
trace_ref 走 artifact
feedback 默认 human_required
```

## 11. 一句话

```text
Agent 是插件，结果有 schema，Intake 做翻译，仲裁做判决。
四者各司其职，任何一方都不越界。
```

## 12. CodeAuthor 能力接口

CodeAuthor 不通过 `AgentManifest` 自批代码，而是通过独立的 provider port 提出候选：

```text
CodeAuthoringProvider
  analyze / propose / propose_tests / repair

LocalCodeAuthoringProvider
  CodeRAG evidence + injected completion; proposal only

optional DshAcpCodeAuthoringProvider
  ACP v1 stdio; explicit command only
```

代码结果仍进入 CodeWorkspace/sandbox/test/review/promotion 链，provider 不能写生产文件、执行生成代码或批准晋升。DSH 是可选 provider，不是 runtime 依赖。
