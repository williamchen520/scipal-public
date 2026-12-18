# 仲裁回路独立化设计

> 状态：设计基线；Phase A–D 已实现（见 §12）。
> 基线：`dev@c2b5dbc2`
> 前置：生信 Agent 接入方案 v0.1  
> 原则：仲裁是系统能力，不属于任何 Agent。

## 1. 问题

当前仲裁不是独立回路，而是 claim 的仲裁状态机：

```text
services/review/tickets.py
  ticket 状态存在 claims.claim_card_events
  action = ticket:open / ticket:accept_main / ...
  get_ticket 直接查询 claims.claim_card_events

routes/arbitration.py
  直接 import services.claims.pg_read
  直接读取 claim evidence 的 paper_id / node_type / node_id

services/claims/service.py::formal_gate
  直接 import services.review.tickets
  直接调用 get_ticket / arbitration_allows_accept
```

后果：

```text
仲裁依赖 claims schema
仲裁依赖文献 evidence 形状
claims 与仲裁双向耦合
computed evidence 无法进入正式仲裁
新 Agent 接入必须改 claims/review
```

## 2. 目标

```text
Agent（literature / code / bio）
  -> EvidenceRef
  -> ArbitrationCase
  -> ArbitrationEngine
  -> ArbitrationDecision
  -> Human approval
```

仲裁核心只认识通用对象：

```text
subject_ref
positions
evidence_refs
agent_refs
policy
```

不认识：

```text
paper_id
node_type
claim_card_events
retriever
code_rag
bio_runner
```

## 3. 领域模型

### 3.1 ArbitrationSubject

```python
@dataclass(frozen=True)
class ArbitrationSubject:
    subject_type: str      # claim | run | artifact
    subject_id: str
    workspace_id: str
```

### 3.2 EvidencePosition

```python
@dataclass(frozen=True)
class EvidencePosition:
    position_id: str
    agent_id: str          # literature_rag / code_rag / bio_runner
    agent_version: str
    stance: str            # supports | opposes | neutral
    evidence_refs: tuple[EvidenceRef, ...]
    rationale: str
    confidence: float | None
```

`EvidenceRef` 使用 `services/evidence/ref.py` 的类型：

```text
literature
code
computed
```

仲裁只读取类型，不解析 provider。

### 3.3 ArbitrationPolicy

```python
@dataclass(frozen=True)
class ArbitrationPolicy:
    policy_id: str
    conflict_rule: str          # supports_and_opposes
    independence_rule: str      # distinct_agents / distinct_sources
    quorum: int
    human_required: bool
```

### 3.4 ArbitrationCase

```python
@dataclass(frozen=True)
class ArbitrationCase:
    case_id: str
    subject: ArbitrationSubject
    policy: ArbitrationPolicy
    positions: tuple[EvidencePosition, ...]
    opened_by: str
    opened_at: str
```

### 3.5 ArbitrationDecision

```python
@dataclass(frozen=True)
class ArbitrationDecision:
    case_id: str
    state: str                  # none | pending | reviewing | accepted | rejected | disputed
    outcome: str                # accepted_main | accepted_side | rejected_rerun | none
    reason: str
    winning_position_id: str | None
    human_required: bool
    policy_id: str
```

## 4. Port / Adapter

### 4.1 ArbitrationPort

```text
evaluate(case) -> ArbitrationDecision
open(case) -> case_id
transition(case_id, action, actor, reason) -> decision
get(case_id) -> case
list(subject_type, subject_id) -> cases
```

实现位置建议：

```text
services/arbitration/contracts.py
services/arbitration/engine.py
services/arbitration/store.py
```

核心约束：

```text
services/arbitration 不得 import services.claims
services/arbitration 不得 import services.review
services/arbitration 不得 import services.evidence providers
只允许 import EvidenceRef 类型和通用异常
```

### 4.2 EvidenceProvider

```text
collect(subject) -> tuple[EvidencePosition, ...]
```

文献 RAG、code RAG、bio runner 各自实现，仲裁不感知。

### 4.3 ArbiterPlugin

```text
assess(case) -> Assessment
```

可选接口。约束：

```text
Arbiter 必须独立注册
不能给自己提交的 position 投票
不能绕过 human_required
不能直接写 arbitration 表
```

## 5. 存储

新增独立 schema：

```text
arbitration.cases
  case_id
  subject_type
  subject_id
  workspace_id
  policy_id
  state
  opened_by
  created_at
  updated_at

arbitration.positions
  position_id
  case_id
  agent_id
  agent_version
  stance
  evidence_refs jsonb
  rationale
  confidence

arbitration.events
  event_id
  case_id
  action
  actor
  payload_json
  created_at
```

说明：

```text
arbitration.events 是仲裁工作流状态
public.audit_events 是跨系统审计
两者不合并
claims.claim_card_events 不再写入 ticket:*
```

历史 ticket 事件：

```text
保留原行，不删除
迁移脚本把 ticket:* 投影到 arbitration.events
标记 legacy_source = claims.claim_card_events
```

## 6. Agent 接入方式

### 6.1 作为证据提供者

```yaml
# plugins/manifests/bio_rnaseq_qc.yaml
id: bio-rnaseq-qc
port: bio_runner
capability_id: cap.bio.rnaseq_qc
agent:
  id: bio_runner
  kind: evidence_provider
```

新 Agent 只需：

```text
实现 EvidenceProvider
提交 EvidenceRef(computed)
注册 manifest
```

不改仲裁代码。

### 6.2 作为仲裁参与者

```yaml
agent:
  id: bio_arbiter
  kind: arbiter
  authority: advisory
```

由 policy 决定是否调用。  
默认：

```text
agent arbiter 只给 assessment
human 保留最终 decision
```

## 7. Claims 如何调用

现在：

```text
claims.formal_gate
  -> services.review.tickets
```

改为：

```text
claims.adapter.build_case(claim)
  -> ArbitrationPort.evaluate(case)
  -> checks["arbitration_resolved"] = decision...
```

claims 不再知道 ticket 存储和状态机。

`routes/arbitration.py` 改为：

```text
ArbitrationService.list_cases(...)
```

不再直接 `pg_read.get_claim`。

## 8. 迁移顺序

### Phase A 契约

```text
定义 dataclass / Port / Decision
不接数据库
用现有 ticket 逻辑做 adapter
```

### Phase B 双读

```text
arbitration schema 建表
历史 ticket:* 投影
claims 仍走旧逻辑，但 UI 可读新 case
```

### Phase C 切换

```text
claims.formal_gate -> ArbitrationPort
routes/arbitration -> ArbitrationService
新 ticket 只写 arbitration.*
```

### Phase D 清理

```text
停止写 claims.claim_card_events 的 ticket:*
保留旧行
移除 claims 对 tickets 的 import
```

## 9. 验收

```text
literature-only case      -> 可开 ticket
computed-only case        -> 可通过，不要求 paper_id
mixed case                -> 同时包含 literature + computed
新 dummy agent            -> 仅注册 manifest 即可提交 position
arbiter plugin            -> 只能 assess，不能直接改 decision
claims                    -> 不再 import services.review.tickets
arbitration core          -> 不 import claims/review/evidence providers
human_required            -> 无法被 Agent 绕过
```

## 10. 不做

```text
不新建第二套证据账本
不把 arbitration 事件写进 claims.claim_card_events
不让 Agent 直接写 arbitration 表
不让 Agent 自批
不把 policy 写死在代码分支里
```

## 11. 待确认

```text
1. arbitration schema 是否独立，还是放 public？
2. ArbiterPlugin 是否允许 binding（非 advisory）？
3. 历史 ticket:* 是否需要在 UI 中保留旧视图？
```

默认建议：

```text
独立 arbitration schema
Arbiter 默认 advisory，human final
历史 ticket 保留只读视图
```

## 12. 实施状态

```text
Phase A  契约 + 内存引擎   DONE  #1369
Phase B  schema + store + backfill + dual read   DONE  #1370
Phase C  claims.formal_gate -> ArbitrationService   DONE  #1371
Phase D  legacy ticket writes disabled   DONE  #1372
```

Phase B 的 migration 为 `087_arbitration_schema.sql`，migrations=88。

当前验证入口：

```text
tests/test_arbitration_contracts.py
tests/test_arbitration_service.py
tests/test_arbitration_ownership.py
tests/test_arbitration_dual_read.py
tests/test_claim_arbitration_gate.py
```
