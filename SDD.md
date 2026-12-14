# SciPal SDD — 人在回路流水线

> 版本：1.0
> 日期：2026-11-28
> 状态：normative；机器可读部分见 `contract/hitl.spec.json`
> 适用：H1–H5、scope gate、仲裁、Harness、Agent intake/feedback、DSH 编排

## 1. 目的

定义整条人在回路流水线**必须成立**的行为，不定义 UI 细节，也不替代
`ARCHITECTURE.json` 的路由契约。

```text
人负责判断
Agent 负责执行
SciPal 负责证据、状态、审计
仲裁负责争议
DSH 只编排
```

## 2. 角色与边界

| 角色 | 可以做 | 不可以做 |
|---|---|---|
| Human | 定义问题、批准、拒绝、仲裁、发布、合并 | 把责任推给模型 |
| DSH | 计划、调用 MCP、重试、展示 | 裁决 claim/证据/发布；直写 SciPal 表 |
| Agent | 执行、产出结果、提交证据 | 直写 arbitration；自批 |
| SciPal | 保存 evidence/claim/artifact/audit | 伪造成功；跳过 human gate |
| Arbitration | 生成 case/decision/feedback | import claims/review/agents |
| Harness | trial/assertion/replay | 作为生产 Agent runtime |

## 3. H1–H5 流水线

```text
H1 定义假说/机制
  -> H2 审阅候选
  -> H3 确认 claim 草稿
  -> H4 个人评估
  -> H5 证据仲裁
```

### H1

```text
输入：问题、范围、机制假设
输出：hypothesis_version（append-only）
约束：不直接产生 accepted claim
```

### H2

```text
输入：proposed candidate
输出：accept / reject / defer
约束：只处理 proposed；relation 仍是 proposal
```

### H3

```text
输入：candidate + evidence
输出：claim draft
约束：至少 1 条 evidence；不能直接 accepted
```

### H4

```text
输入：claim draft
输出：working_supported / working_refuted / inconclusive / parked
约束：不改 claim 的 formal 状态
```

### H5

```text
输入：disputed evidence
输出：accept_main / accept_side / reject_rerun / disputed
约束：仲裁独立；未解决时阻断 accept
```

## 4. 不变量

| ID | 不变量 |
|---|---|
| I1 | H1→H2→H3→H4→H5 顺序不可跳；每次迁移必须留事件 |
| I2 | 仲裁核心不 import `services.claims` / `services.review` / `services.agents` |
| I3 | Agent 不直接写 `arbitration.cases` / `arbitration.events` |
| I4 | `working -> formal` 必须过 scope gate |
| I5 | formal 必须有 evidence、snapshot、anchor；stale anchor 不得通过 |
| I6 | H5 未解决时，formal accept 必须被阻断 |
| I7 | 执行失败必须进入 retry 或 `waiting_human`，不得伪成功 |
| I8 | HITL 状态只能由 human action 迁移 |
| I9 | DSH 只编排，不裁决 claim/证据/发布 |
| I10 | 每个状态迁移必须写 audit event |
| I11 | Harness 不是生产 Agent runtime；不得写 claims/publication/arbitration 表 |

## 5. Scope gate

```text
working
  -> formal

阻断条件：
  evidence 缺失
  snapshot 过期
  anchor stale
  H5 未解决
  human 未批准
```

规则：

```text
H5 未解决 -> accept 阻断
formal -> working 只能由 human 显式操作
```

## 6. HITL 状态机

```text
none
  -> pending
  -> reviewing
  -> accepted_main | accepted_side
  -> rejected_rerun
  -> disputed
```

迁移（与 `services/arbitration/transitions.py` 一致）：

```text
none -> pending
pending -> reviewing
pending -> disputed
reviewing -> accepted_main
reviewing -> accepted_side
reviewing -> rejected_rerun
reviewing -> disputed
disputed -> reviewing
disputed -> rejected_rerun
accepted_main -> disputed
accepted_side -> disputed
rejected_rerun -> reviewing
```

禁止：

```text
Agent 自动 accepted_*
DSH 自动 disputed
无 human_action 的迁移
```

## 7. 失败处理

### 执行失败

```text
error
  -> retry/backoff
  -> failed
  -> waiting_human
  -> approve -> queued rerun
  -> reject  -> closed
```

### MCP/DSH 失败

```text
MCP down
  -> 不进入裁决
  -> task_id 持久化
  -> human retry
  -> 不得伪造成功
```

### 仲裁未决

```text
H5 = disputed
  -> accept 阻断
  -> 进入 HITL queue
  -> human 重新打开或拒绝
```

### 证据过期

```text
anchor stale
  -> 必须 reanchor
  -> 重新 snapshot
  -> 再走 scope gate
```

## 8. 接口契约

| 接口 | 输入 | 输出 | 约束 |
|---|---|---|---|
| `ArbitrationIntake` | `AgentResult` / `EvidencePosition` | `ArbitrationCase` | schema 校验；不允许裸 dict |
| `ArbitrationDecision` | case + positions | decision + feedback | 独立仲裁 |
| `FeedbackRouter` | `ArbitrationFeedback` | Agent 参数更新 | bounds / human_required |
| `ClaimSnapshotPort` | claim_id | snapshot | formal 一致性 |
| `ArtifactManifest` | artifact payload | manifest + events | publication gate |
| `HITL queue` | task_id | state transition | human action only |

## 9. 审计

每个迁移至少记录：

```text
event_id
subject_id
from_state
to_state
actor
timestamp
reason
evidence_refs
```

禁止：

```text
删除历史
覆盖旧 decision
无 actor 的状态变更
```

## 10. 强制方式

```text
contract/hitl.spec.json       机器可读不变量
tests/test_hitl_sdd.py        不变量存在性测试
contract/spec.json            架构契约（路由/运行）
ARCHITECTURE.json             路由真相
codemap.md                    DSH 导航投影
```

## 11. 生物信息 Agent 接入 - 门禁约束

### 路径与权限

```text
agent_plugins/bio/          插件层
  只读消费者
  只产出 BioArtifact
  无核心状态写入权限
  禁止向上渗透
```

### 静态门禁

```text
允许：agent_plugins._sdk + stdlib + 明确列出的科学计算库
禁止：services.* / routes.* / mcp_server.* / db.*
禁止：claims / arbitration / publication / harness 裸 SQL
禁止：自定义 retry/backoff
禁止：直调 transition / ensure_case / evaluate_subject
注释不豁免；违规直接阻断合并
```

### 运行时契约

```text
入口：agent_plugins/_sdk/bridge.py
输入：BioInput
输出：BioArtifact + EvidenceRef
异常：BioFailure
scope：非生信 analysis_type -> scope_rejected，不调用 plugin
原生异常：转 tool_error，不击穿主流程
禁止：自由文本直接进仲裁
禁止：bio 修改 claim/arbitration 状态
```

### Harness

```text
核心基线：
  arbitration case -> decision
  claims working -> formal gate
  HITL pending -> reviewing -> accepted/rejected
bio 断言：
  BioArtifact schema / audit fields / BioFailure

实现：
  services/harness/baselines.py
  scripts/seed_harness_baselines.py
  故障隔离：bio 断言失败不改变 core run 状态
```

### 升级路径

如果确实需要修改 domain 仲裁、状态机或主表结构：

```text
1. 架构评审
2. 更新 SDD.md
3. 更新门禁规则与测试
4. 人类批准
5. 再开发
```

禁止：

```text
先开发再补评审
用临时分支/注释绕过
擅自放宽 allowlist
```

## 12. 非目标

```text
不替代 ARCHITECTURE.json
不做第二套 claim/evidence 账本
不让 DSH 成为裁决者
不让 Harness 成为生产运行时
不自动批准 formal/publication/merge
```
