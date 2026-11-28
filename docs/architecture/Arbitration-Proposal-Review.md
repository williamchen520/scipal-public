# 仲裁回路：Proposal / Batch Review 设计

状态：设计已评审；**Stage 1（schema）已实现**，业务逻辑未接
范围：单人、单工作空间、单人唯一评审结论；不含多人协同、双审、会签、第三方裁决、分歧策略。

## 1. 设计原则

```text
提案不可删除、不可原地覆盖
状态变更与审计同事务
批量只是同一个提交动作，不是同一个事务
每条提案独立校验、独立事务、独立重生成任务
证据 JSON 树 + 锚点全程只读
approve 只写审定观点库；reject 只派生重生成任务
```

现有 `claim_cards` 继续表示当前 claim；本设计新增 **proposal 层**，不把 proposal 状态塞进 `claim_cards.status`。

---

## 2. 状态机

### 2.1 状态

`draft` 是可编辑草稿区，不直接进入正式提案账本；正式 proposal 从 `pending_review` 开始。

| 状态 | 存储 | 含义 | 终态 |
|---|---|---|---|
| `draft` | `proposal_drafts` | 可编辑草稿，尚未提交仲裁 | 否 |
| `pending_review` | `claim_proposals` | 待人工仲裁 | 否 |
| `approved` | `claim_proposals` | 通过，写入审定观点库 | 是 |
| `rejected` | `claim_proposals` | 驳回，已触发重生成 | 是（本身不再流转） |

`rejected` 本身是终态；“重生成”不是把 rejected 改回 draft，而是创建一条新的草稿 child，再由 child 提交为新的 `pending_review` proposal。

### 2.2 允许流转

```text
draft --submit----------------> pending_review
pending_review --approve------> approved
pending_review --reject-------> rejected
rejected --regeneration-------> new draft (parent_proposal_id=rejected)
new draft --submit------------> pending_review
```

### 2.3 禁止流转

```text
draft -> approved / rejected
pending_review -> draft
approved -> any
rejected -> pending_review / approved
任何跨状态跳转
任何删除 / 原地改 payload
```

`draft` 允许编辑，但编辑只发生在草稿区；一旦 submit，正式 proposal 的 payload 不可变。

### 2.4 版本链

```text
root_proposal_id
  └─ version 1 (pending_review/approved/rejected)
       ├─ version 2 (manual revision)
       └─ version 2 (regeneration child)
```

- `proposal_id` 全局唯一。
- `parent_proposal_id` 只指向已存在的正式提案；child 由 rejected 派生。
- `version_no` 在同一 `root_proposal_id` 内递增。
- 一个 `rejected` 提案最多产生一个 regeneration child；任务重试复用该 child，不新增版本。
- 每次状态变更递增 `state_version`，批量提交可带 `expected_state_version` 做乐观锁。
- 草稿编辑不进入正式版本链；`proposal_drafts` 只保留当前草稿与提交记录，不作为历史提案节点。

---

## 3. 数据模型

以下为新增表；均带 `workspace_id`，当前固定 `ws_default`。

### 3.1 `proposal_batches`

```sql
CREATE TABLE proposal_batches (
  batch_op_id        uuid PRIMARY KEY,
  workspace_id       text NOT NULL,
  actor_id           text NOT NULL,
  action             text NOT NULL CHECK (action IN ('approve','reject')),
  request_hash       text NOT NULL,
  item_count         integer NOT NULL CHECK (item_count > 0 AND item_count <= 100),
  created_at         timestamptz NOT NULL DEFAULT now()
);
```

### 3.2 `proposal_drafts` / `claim_proposals`

> DDL 执行顺序：先创建 `claim_proposals`，再创建 `proposal_drafts`（其外键引用前者），最后创建 `proposal_evidence`。下文为字段分组，不是可直接执行的顺序。

### 3.2a `proposal_drafts`（可编辑草稿区）

```sql
CREATE TABLE proposal_drafts (
  draft_id             uuid PRIMARY KEY,
  workspace_id         text NOT NULL,
  claim_id             text NOT NULL,
  root_proposal_id     uuid NULL,
  parent_proposal_id   uuid NULL REFERENCES claim_proposals(proposal_id),
  origin               text NOT NULL CHECK (origin IN ('initial','manual_revision','regeneration')),
  title                text NOT NULL,
  claim_text           text NOT NULL,
  claim_type           text NOT NULL,
  evidence_root_id     text NOT NULL,
  evidence_tree        jsonb NOT NULL,
  evidence_hash        text NOT NULL,
  evidence_source_kind text NOT NULL CHECK (evidence_source_kind IN ('literature','code')),
  state                text NOT NULL DEFAULT 'editing'
                       CHECK (state IN ('editing','submitted','discarded')),
  submitted_proposal_id uuid NULL REFERENCES claim_proposals(proposal_id),
  created_by           text NOT NULL,
  created_at           timestamptz NOT NULL DEFAULT now(),
  updated_at           timestamptz NOT NULL DEFAULT now(),
  UNIQUE (submitted_proposal_id)
);
```

草稿区允许编辑；提交时插入 `claim_proposals`，并把 `state` 置为 `submitted`。草稿不进入正式版本链。

```sql
CREATE TABLE claim_proposals (
  proposal_id           uuid PRIMARY KEY,
  source_draft_id       uuid NULL,
  workspace_id          text NOT NULL,
  claim_id              text NOT NULL,
  root_proposal_id      uuid NOT NULL,
  parent_proposal_id    uuid NULL REFERENCES claim_proposals(proposal_id),
  version_no            integer NOT NULL CHECK (version_no >= 1),
  origin                text NOT NULL CHECK (origin IN ('initial','manual_revision','regeneration')),
  state                 text NOT NULL CHECK (state IN ('pending_review','approved','rejected')),
  state_version         integer NOT NULL DEFAULT 0,
  title                 text NOT NULL,
  claim_text            text NOT NULL,
  claim_type            text NOT NULL,
  evidence_root_id      text NOT NULL,
  evidence_tree         jsonb NOT NULL,
  evidence_hash         text NOT NULL,
  evidence_source_kind  text NOT NULL CHECK (evidence_source_kind IN ('literature','code')),
  review_note           text NOT NULL DEFAULT '',
  decided_by            text NULL,
  decided_at            timestamptz NULL,
  approved_viewpoint_id text NULL,
  created_by            text NOT NULL,
  created_at            timestamptz NOT NULL DEFAULT now(),
  updated_at            timestamptz NOT NULL DEFAULT now(),
  UNIQUE (root_proposal_id, version_no),
  UNIQUE (parent_proposal_id, origin)
);
```

约束/索引：

```text
CHECK (parent_proposal_id IS NULL OR parent_proposal_id <> proposal_id)
UNIQUE INDEX one_regeneration_child
  ON claim_proposals(parent_proposal_id)
  WHERE origin = 'regeneration'
INDEX (workspace_id, state, updated_at)
INDEX (claim_id, root_proposal_id, version_no)
```

`payload` 字段（title/claim_text/claim_type/evidence_*）一旦插入不可更新；触发器只允许更新 `state`、`state_version`、`review_note`、`decided_*`、`approved_viewpoint_id`、`updated_at`。

### 3.3 `proposal_evidence`

一份 proposal 的根证据树；原始锚点只读。

```sql
CREATE TABLE proposal_evidence (
  evidence_id       uuid PRIMARY KEY,
  proposal_id       uuid NOT NULL REFERENCES claim_proposals(proposal_id),
  workspace_id      text NOT NULL,
  root_node_id      text NOT NULL,
  source_kind       text NOT NULL CHECK (source_kind IN ('literature','code')),
  document_id       text NOT NULL,
  document_version  text NULL,
  section_path      jsonb NOT NULL DEFAULT '[]',
  anchor            jsonb NOT NULL,
  source_marker     jsonb NOT NULL DEFAULT '{}',
  tree_json         jsonb NOT NULL,
  tree_hash         text NOT NULL,
  created_at        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (proposal_id, root_node_id)
);
```

锚点格式：

```json
// literature
{"kind":"literature","char_start":120,"char_end":240,"line_start":8,"line_end":11}
// code
{"kind":"code","file_path":"services/x.py","ast_node":"FunctionDef:run","line_start":40,"line_end":73}
```

禁止 `UPDATE/DELETE`；触发器拒绝。`anchor`、`tree_json`、`tree_hash` 永不改。

### 3.4 `proposal_operations`（幂等）

```sql
CREATE TABLE proposal_operations (
  operation_id      uuid PRIMARY KEY,
  batch_op_id       uuid NOT NULL REFERENCES proposal_batches(batch_op_id),
  proposal_id       uuid NOT NULL REFERENCES claim_proposals(proposal_id),
  action            text NOT NULL CHECK (action IN ('approve','reject')),
  request_hash      text NOT NULL,
  result_status     text NOT NULL CHECK (result_status IN ('succeeded','blocked')),
  result_json       jsonb NOT NULL,
  created_at        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (batch_op_id, proposal_id)
);
```

### 3.5 `proposal_audit`（append-only 账本）

```sql
CREATE TABLE proposal_audit (
  audit_id           uuid PRIMARY KEY,
  workspace_id       text NOT NULL,
  batch_op_id        uuid NULL REFERENCES proposal_batches(batch_op_id),
  task_id            uuid NULL,
  proposal_id        uuid NOT NULL,
  parent_proposal_id uuid NULL,
  evidence_root_id   text NOT NULL,
  action             text NOT NULL CHECK (action IN ('submit','approve','reject','regenerate','supersede')),
  result             text NOT NULL CHECK (result IN ('succeeded','blocked')),
  from_state         text NULL,
  to_state           text NULL,
  reason             text NOT NULL DEFAULT '',
  actor_id           text NOT NULL,
  created_at         timestamptz NOT NULL DEFAULT now(),
  metadata           jsonb NOT NULL DEFAULT '{}'
);
```

- 一次状态变更一条；批量中每条独立。
- 审计只 INSERT；`UPDATE/DELETE` 触发器拒绝。
- `(batch_op_id, proposal_id, action)` 唯一（成功记录）；失败预检可记录 `result=blocked`，不改变状态。

### 3.6 `regeneration_tasks`

```sql
CREATE TABLE regeneration_tasks (
  task_id             uuid PRIMARY KEY,
  workspace_id        text NOT NULL,
  parent_proposal_id  uuid NOT NULL REFERENCES claim_proposals(proposal_id),
  batch_op_id         uuid NULL,
  status              text NOT NULL CHECK (status IN ('queued','running','succeeded','failed','dead')),
  attempt             integer NOT NULL DEFAULT 0,
  max_attempts        integer NOT NULL DEFAULT 3,
  lease_until         timestamptz NULL,
  worker_id           text NULL,
  child_proposal_id   uuid NULL,
  last_error          text NULL,
  evidence_snapshot_hash text NOT NULL,
  created_at          timestamptz NOT NULL DEFAULT now(),
  updated_at          timestamptz NOT NULL DEFAULT now(),
  UNIQUE (parent_proposal_id)
);
```

### 3.7 `viewpoint_entries`（审定观点库）

```sql
CREATE TABLE viewpoint_entries (
  viewpoint_id       uuid PRIMARY KEY,
  proposal_id        uuid NOT NULL UNIQUE REFERENCES claim_proposals(proposal_id),
  workspace_id       text NOT NULL,
  claim_id           text NOT NULL,
  title              text NOT NULL,
  claim_text         text NOT NULL,
  evidence_root_id   text NOT NULL,
  evidence_hash      text NOT NULL,
  approved_by        text NOT NULL,
  approved_at        timestamptz NOT NULL,
  state              text NOT NULL DEFAULT 'active' CHECK (state IN ('active','archived'))
);
```

`proposal_id` 唯一保证同一个提案只能入库一次。

---

## 4. 批量接口

### 4.1 `POST /api/claim-proposals/batch-review`

单条操作 = `items` 长度为 1，不提供第二套单条语义。

请求：

```json
{
  "batch_op_id": "01J8Z6Y3V6Q4W5X7Y8Z9A0B1C2",
  "action": "reject",
  "items": [
    {
      "proposal_id": "01J8Z6Y3V6Q4W5X7Y8Z9A0B1C2",
      "expected_state": "pending_review",
      "expected_state_version": 3,
      "reason": "证据只来自单篇回顾性研究，需重生成更弱表述"
    },
    {
      "proposal_id": "01J8Z6Y3V6Q4W5X7Y8Z9A0B1C3",
      "expected_state": "pending_review",
      "expected_state_version": 1,
      "reason": "原始证据锚点已归档"
    }
  ],
  "note": "batch-level note (optional)"
}
```

通过时 `action=approve`，`reason` 可选；驳回时 `reason` 必填。

响应 `200`（部分成功）：

```json
{
  "batch_op_id": "01J8Z6Y3V6Q4W5X7Y8Z9A0B1C2",
  "action": "reject",
  "summary": {"total": 2, "succeeded": 1, "failed": 1},
  "results": [
    {
      "proposal_id": "01J8Z6Y3V6Q4W5X7Y8Z9A0B1C2",
      "ok": true,
      "from_state": "pending_review",
      "to_state": "rejected",
      "audit_id": "aud_...",
      "task_id": "task_...",
      "replayed": false
    },
    {
      "proposal_id": "01J8Z6Y3V6Q4W5X7Y8Z9A0B1C3",
      "ok": false,
      "from_state": "pending_review",
      "to_state": "pending_review",
      "error_code": "EVIDENCE_ARCHIVED",
      "message": "原始证据锚点已归档，提案保持 pending_review",
      "audit_id": "aud_...",
      "replayed": false
    }
  ]
}
```

重复同一 `batch_op_id + proposal_id`：

```json
{
  "proposal_id": "...",
  "ok": true,
  "replayed": true,
  "result": {"status": "rejected", "task_id": "task_..."}
}
```

错误码：

```text
400 INVALID_BATCH / DUPLICATE_ITEM / MISSING_REASON
401 AUTH_REQUIRED
403 HUMAN_ACTION_REQUIRED
404 PROPOSAL_NOT_FOUND
409 IDEMPOTENCY_MISMATCH / STATE_CONFLICT / REGEN_IN_FLIGHT
413 BATCH_TOO_LARGE (hard cap 100)
```

---

## 5. 单条处理事务

每条 item 独立，伪代码：

```text
with transaction:
  SELECT proposal FOR UPDATE
  verify state == expected_state
  verify state_version == expected
  verify evidence root/hash valid
  verify no running regeneration task for proposal
  if reject:
     UPDATE state=rejected, state_version+1
     INSERT audit(result=succeeded, task_id)
     INSERT regeneration_task(queued)
  if approve:
     INSERT viewpoint_entries ON CONFLICT proposal_id DO NOTHING
     UPDATE state=approved
     INSERT audit
  INSERT proposal_operations(unique batch+proposal)
```

任何一步失败：该 item 回滚；写入 blocked 审计/operation result；继续下一条。

批量事务边界：

```text
batch header: 1 次
each item:   独立事务
禁止整批 rollback
```

---

## 6. 任务队列隔离与重试

### 6.1 派发

- 驳回事务内插入 `regeneration_tasks(status=queued)`，并与 `proposal_operations`、audit 同事务。
- 任务 payload 只带 `task_id`、`parent_proposal_id`、`evidence_snapshot_hash`。
- Worker 从 `proposal_evidence` 读取 `tree_json`，不接收调用方拼装的文本。

### 6.2 隔离

```text
一条 rejected proposal -> 一个 task -> 一个 child proposal
task 之间不共享可变 context
每条 task 使用独立 temp dir / 独立 evidence snapshot
原始 evidence_tree 只读
```

- `UNIQUE(parent_proposal_id)` 防止重复任务。
- `SELECT ... FOR UPDATE SKIP LOCKED` + `lease_until` 防并发重复消费。
- 每个 worker 只处理自己的 task_id；不按 claim/paper 全局缓存。

### 6.3 重试

```text
attempt < max_attempts:
  failed -> queued (attempt+1)
  child_proposal_id 为空时重试
  child 已存在则标记 succeeded，不重复生成
attempt >= max_attempts:
  failed -> dead，旧 proposal 维持 rejected
  audit regenerate/blocked
```

失败不会改变父提案 `rejected` 状态，也不会创建空 child。

---

## 7. 前置校验门禁

按顺序：

```text
G0 认证：登录 + human action token
G1 batch：action 合法、items 非空、<=100、proposal_id 不重复
G2 幂等：batch_op_id + proposal_id 已有 operation
     - 同 request_hash -> replay
     - 不同 request_hash -> 409 IDEMPOTENCY_MISMATCH
G3 提案：存在、workspace 匹配、state=pending_review
G4 乐观锁：expected_state_version 匹配
G5 证据：root_node_id 存在、tree_json schema 合法、tree_hash 匹配
G6 锚点：literature offset/section 可定位；code file/AST/line 可定位
G7 来源状态：original evidence 未 archived/invalid
G8 任务冲突：该 proposal 无 running/queued regeneration task
G9 版本链：parent/root/version_no 完整；无循环
G10 驳回：reason 非空
G11 通过：viewpoint_entries 不存在同 proposal_id（或幂等复用）
G12 DB：条件 UPDATE + row lock；0 rows -> STATE_CONFLICT
```

校验失败：

```text
状态不变
写 blocked audit + proposal_operations(result=blocked)
返回该 item 的 error_code/message
继续其他 item
```

---

## 8. 回归测试用例清单（CI 门禁）

### 状态机

- `SM-01` draft 不能直接 approve/reject
- `SM-02` pending_review approve -> approved
- `SM-03` pending_review reject -> rejected + task
- `SM-04` approved 不能再 reject
- `SM-05` rejected 不能回 pending_review
- `SM-06` 任何状态不能原地改 payload
- `SM-07` 版本链 parent/root/version 完整
- `SM-08` 同一 rejected 只生成一个 child

### 批量

- `BT-01` 单条数组等价单条操作
- `BT-02` 一条成功一条失败，部分成功
- `BT-03` 重复 proposal_id -> 400
- `BT-04` 空 items -> 400
- `BT-05` >100 -> 413
- `BT-06` 每条独立事务；失败条不回滚成功条
- `BT-07` 批量通过写 viewpoint 一次
- `BT-08` 批量驳回每条独立 task

### 幂等/并发

- `ID-01` 同 batch+proposal 重放不重复任务
- `ID-02` 同 batch 不同 payload -> 409
- `ID-03` 同 proposal 不同 batch 并发 -> 一个成功一个 STATE_CONFLICT
- `ID-04` 快速连点 approve 两次
- `ID-05` 快速连点 reject 两次
- `ID-06` approve 与 reject 并发

### 证据

- `EV-01` literature 偏移/章节路径正确
- `EV-02` code 文件/AST/行号正确
- `EV-03` evidence_hash 不匹配 -> block
- `EV-04` 原始锚点 archived -> block
- `EV-05` 只传纯文本、无元信息 -> block
- `EV-06` 证据 UPDATE/DELETE 被拒绝

### 任务

- `TK-01` 重生成中途失败，父保持 rejected
- `TK-02` retry 不产生重复 child
- `TK-03` child 已存在时任务成功收尾
- `TK-04` lease 过期被重新领取
- `TK-05` max_attempts 后 dead
- `TK-06` 两 worker 不重复消费

### 审计

- `AU-01` 每个状态变更一条 audit
- `AU-02` 所有 audit 有 batch/task/parent/evidence root/actor/time
- `AU-03` audit 不可 update/delete
- `AU-04` replay 不重复 audit

### 现有链路

- `IN-01` approved 写入 viewpoint 后可被检索
- `IN-02` rejected 不进入 viewpoint/index
- `IN-03` 现有 claim_cards 不被 proposal 流程覆盖
- `IN-04` 同一 paper 的 versioned alias 只算一篇独立论文

---

## 9. 与现有系统的对接

### 检索引擎

- proposal 创建前，由检索/解析层生成证据树：
  - literature: document_id + section_path + char/line offset + source_marker
  - code: file_path + AST node + line range
- 只接受结构树，不接受 `quote` 纯文本作为 proposal evidence。
- 现有 `claim_card_evidence` 作为当前 claim 的快照；proposal evidence 独立存储，不覆盖。
- 复用现有独立论文校验，并调用 `canonical_paper_id` 做别名归一。

### 观点入库

- approve 事务写 `viewpoint_entries`；不直接修改 `claim_cards`。
- 下游索引由 outbox/worker 消费 `viewpoint_entries`；失败可重试。
- `viewpoint_entries.proposal_id` 唯一，防重复入库。

### 现有 claim 审计

- `claim_card_events` 保留；proposal audit 是更细的账本。
- 可在 approve/reject 成功后追加一条 summary 到 claim_card_events，但不能替代 proposal audit。

---

## 10. 风险点

```text
R1 viewpoint 写入与 proposal 状态同库事务，外部索引必须 outbox，避免 approved 但未入库
R2 rejected 状态 + audit + regeneration task 必须同事务创建，避免漏任务；不另用 outbox 派发内部任务
R3 child 创建必须幂等，避免 retry 生成多个版本
R4 evidence tree 体积可能大；JSONB 需大小上限和 schema 校验
R5 批量最多 100 条，但每条独立事务；禁止整批单事务或整批回滚
R6 现有 claim_cards 状态语义不能与 proposal 状态混用
R7 单人假设必须写入约束/文档；未来多人评审另建角色/意见表
R8 证据归档状态是外部事实，校验时必须实时查询，不信任 proposal 缓存
R9 审计表只 INSERT；必须用 DB 权限/触发器双重保护
```

## 11. 最终决策（已评审）

以下决策已确定，作为实现依据：

```text
1. draft 是 proposal_drafts 可编辑草稿区
   - 提交时创建不可变 claim_proposals
   - 草稿编辑不进入正式版本链
   - 自动保存不产生 proposal 节点

2. 一个 rejected 只允许一个 regeneration child
   - 任务重试复用同一个 child
   - 人工多方向探索走 manual_revision / alternate_proposal，不放开 regeneration fork

3. 批量上限 100，配置项 MAX_BATCH_ITEMS
   - 超限返回 413
   - 不自动拆分 batch

4. approve 只写 viewpoint_entries
   - 不直接修改 claim_cards
   - 下游索引通过 outbox
   - Claims 页面通过 claim_id 链接已批准 viewpoint

5. rejected + audit + regeneration_tasks 同事务
   - outbox 只用于外部索引，不用于内部任务派发
```

实现顺序必须是：

```text
1. 新表 + 约束/触发器
2. draft submit + state transition
3. batch review + per-item transaction
4. regeneration worker + retry
5. viewpoint outbox
6. UI
7. CI 回归用例
```

## 12. 实施状态

```text
done:   migration 077 proposal review foundation
        tables + constraints + immutability triggers
done:   migration lock 78
done:   draft submit + immutable proposal + submit audit
done:   batch review API + per-item transactions + idempotency + partial success
done:   approve -> viewpoint_entries; reject -> regeneration_tasks
done:   regeneration worker lease/retry/child-draft idempotency
done:   viewpoint outbox + DB FTS index worker + proposal list API
pending: UI, full DB integration tests
note:   spec_compile contract app startup currently exceeds 30s timeout



```
