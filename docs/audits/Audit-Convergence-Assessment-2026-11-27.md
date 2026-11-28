# Audit Convergence Assessment（M4b 预研）

日期：2026-11-27
范围：五套审计的存量与收敛成本
结论：**先不迁移历史，继续双写，按 cutoff 再迁**

## 1. 存量

| Source | 行数 | 最近写入 |
|---|---:|---|
| claims.claim_card_events | 101 | 2026-11-26 |
| lib_ws_default.proposal_audit | 3 | 2026-11-26 |
| publication.artifact_manifest_events | 26 | 2026-11-25 |
| publication.viewpoint_outbox | 0 | — |
| public.audit_events | 0 | — |

合计 legacy 约 130 行；统一表尚无历史数据。

## 2. 字段差异

```text
claim_card_events
  event_id, claim_id, action, actor, note, created_at

proposal_audit
  audit_id, batch_op_id, task_id, proposal_id, parent_proposal_id,
  evidence_root_id, action, result, from_state, to_state, reason, actor_id,
  metadata, created_at

artifact_manifest_events
  event_id, artifact_id, action, actor, note, created_at

viewpoint_outbox
  event_id, viewpoint_id, status, attempts, worker_id, last_error, created_at

audit_events
  event_id, aggregate_type/id, action, result, actor_id,
  before/after, reason, evidence_root_id, batch_op_id, task_id,
  metadata, created_at
```

结论：`audit_events` 足够承载语义，但历史表缺少 `before/after`，只能做 **source metadata**，不能伪造。

## 3. 建议

```text
M4b1 继续双写（当前）
M4b2 设定 cutoff（例如 2026-12-15）
M4b3 只迁移 cutoff 前的历史为 source=legacy 的只读事件
M4b4 新表成为唯一写入面
M4b5 旧表转只读/归档
```

不立即迁移的原因：

```text
历史量小，迁移收益低
字段不完整，迁移会制造伪 before/after
双写尚未积累统一表数据
需要先验证 audit_events 的查询和审计用例
```

## 4. 验收门槛

```text
双写至少覆盖 2 周
audit_events 行数 > 0 且有真实查询用例
历史迁移脚本 dry-run 通过
迁移后行数/哈希对账一致
```

## 5. 产物

```text
scripts/audit_convergence_assess.py
docs/audits/Audit-Convergence-Assessment-2026-11-27.md
```
