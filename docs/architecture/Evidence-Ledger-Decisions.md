# 证据账本：四项决策表

> 日期：2026-11-18  
> 状态：Q1/Q2 契约已落地；Q3/Q4 已定方向，待迁移  
> 目的：保留选择过程，防止以后重新拍脑袋

---

## D1：EvidenceUnit 单表 + unit_role

| 选项 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| A. 单表 + `unit_role` | event 目标统一、状态机统一、迁移少 | 语义混叠、查询必须带 role | **采用** |
| B. EvidenceUnit + ClaimUnit 分表 | 语义清晰、约束强 | 多态 event、edge、状态机重复 | 暂不 |
| C. 基表 + 扩展表 | 公共字段不重复、类型清晰 | join 多、早期复杂 | 暂不 |

采用 A 的硬约束：

```text
unit_role = evidence | answer_claim | manuscript_claim
role 不允许运行时修改
evidence 必须有 source_ref.version + content_hash
answer_claim 必须有 answer_version_id
所有查询强制带 role
```

触发拆 B 的条件：

```text
出现同一 unit 既是证据又是主张
role 专用字段 > 5 个
审计要求禁止语义混用
```

---

## D2：AnswerVersion 存 manifest + 文本对象

| 选项 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| A. 存完整 AnswerVersion | 精确回放、diff 直接 | 文本/claims 可能不一致、重复 | 可选 |
| B. 由 accepted units 确定性渲染 | 单一事实源、存储小 | LLM 非确定、renderer 漂移、不能精确回放 | 不采用 |
| C. manifest + 文本对象 | 可查询 + 可精确回放 | 实现稍多 | **采用** |

结构：

```text
AnswerVersion
  answer_id
  parent_answer_id
  claims[]
  cited_unit_ids[]
  renderer_version
  prompt_version
  model_version
  answer_text_hash
  snapshot_id
```

要求：

```text
AnswerVersion 不可变
首版 parent 为空，后续必填
answer_text_hash 可重算
每个 cited_unit_id 必须存在
```

---

## D3：哈希链按 answer，workspace 做 Merkle 锚定

| 选项 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| A. 全局单链 | 全局全序、验证简单 | 写入串行、租户耦合、隐私差 | 不采用 |
| B. workspace 链 | 租户隔离、可并行 | 无跨 workspace 全序 | 作为上层 |
| C. answer/ledger 链 | 回放自然、并行最好 | 无跨回答全序 | **主链** |
| D. round 链 | 单轮纠偏清晰 | 多轮碎片化 | 不采用 |

采用：

```text
chain_id = answer_id
prev_event_hash / event_hash
workspace 定期把 answer head 做 Merkle root
```

---

## D4：REJECT 后同步重生成 vs outbox

| 选项 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| A. 同步 API | 简单、立即返回 | LLM 慢、超时、重试重复 | 不采用 |
| B. 纯 outbox | API 快、可重试 | 最终一致、要 worker | 可选 |
| C. REJECT + round + outbox 同事务 | 审计立即落库、执行异步 | 需要 worker/幂等 | **采用** |

采用：

```text
事务内：
  REJECT event
  round = regen_pending
  outbox row

API：
  accepted + pending

worker：
  SKIP LOCKED
  idempotency_key
  max_attempts
  超时 -> unresolved
```

不采用：

```text
内存队列
HTTP 内等 LLM
无幂等重试
```

---

## 当前落地状态

```text
D1  unit_role 字段 + 校验        DONE（契约层）
D2  answer_text_hash + manifest   DONE（契约层）
D3  per-answer chain              DONE（action/revision）
D4  outbox                        PLANNED
```

“DONE（契约层）” 的含义：

```text
字段和校验已加
PG 表/触发器/worker 还没迁
```

---

## 一句话

```text
先保审计正确性
再保可回放
最后才追求存储和性能的优雅
```
