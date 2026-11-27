# 系统治理预研计划表

> 定位：治理改造的预研/决策台账，不替代设计表 1/2。
> 原则：先预研、再小步实现；每项必须有边界和退出条件。

## 表 1：预研项

| ID | 预研/改造项 | 假设 | 状态 | 决策 | 关联 PR |
|---|---|---|---|---|---|
| M1a | ClaimSnapshotPort | Publication 可去掉直接 claim 表查询 | 已完成 | 采用端口，行为不变 | #1343 |
| M1b | artifact source claim snapshots | 新 artifact 应冻结 claim 投影 | 已完成 | 采用 JSONB 快照，legacy 回退 | #1344 |
| M2a | ViewpointPublisher 端口 | Review 不应直接写 Publication 表 | 已完成 | 同步端口，够当前单人场景 | #1345 |
| M2b | ProposalApproved 异步事件 | 事件化解耦优于同步端口 | 暂缓 | 当前收益不足，等多消费者出现 | — |
| M3a | EvidenceRef 统一类型 | claim/proposal 证据可共享同一引用模型 | 已完成 | 已加类型与适配器，不改表 | 待定 |
| M3b | EvidenceRef 持久化统一 | 两套证据表可收敛 | 未启动 | 等 M3a 适配器稳定后再评估 | — |
| M4a | AuditEvent 统一信封 | 审计可共享同一事件模型 | 已完成 | 新表 + Proposal/Artifact 双写；旧表未迁移 | 待定 |
| M4b | 审计收敛 | 四套审计可迁移到统一表 | 未启动 | 等 M4a 稳定后评估 | — |
| M5a | 数据所有权契约 | 先写清 owner 再迁移 | 已完成 | 文档，无物理迁移 | 待定 |
| M5b | Claims/Publication schema 拆分 | 共享 schema 是耦合根因之一 | 未启动 | 等 M5a 评审 | — |
| M6a | Proposal read projection | UI 列表可走只读 projection | 已完成 | route 不再拼 SQL | 待定 |
| M6b | Claim detail projection | claim 详情 UI 可走只读投影 | 已完成 | claim route 不再直接 pg_read | 待定 |
| M6c | Artifact detail projection | artifact 详情可一次读取 | 已完成 | 新 projection endpoint + UI 单次调用 | 待定 |
| M6d | Evidence audit projection | claim 证据审计可走投影 | 已完成 | route 不再内联审计计算 | 待定 |
| M6e | 全站 read model | 其他 UI 也可隔离 | 未启动 | 按页面推进 | — |

## 表 2：M2a 记录

```text
目标      Review 不再直接 INSERT viewpoint_entries
方案      Publication publish_viewpoint 同步端口
结果      review 只调用端口；Publication 拥有写入
未做      异步 ProposalApproved 事件
原因      单人系统，approve 需要同步 viewpoint_id
          异步会引入事件表、worker、最终一致性、重试
结论      M2a 足够；M2b 暂缓
```

## 表 3：M3 边界

```text
M3a
  EvidenceRef dataclass
  from_claim_row / from_tree / to_tree
  不改 schema
  不改现有 evidence tree hash

M3b
  再评估是否统一持久化
  需要迁移 claim_card_evidence / proposal_evidence
```

## 表 4：退出条件

```text
M3a 退出
  round-trip 测试通过
  claim evidence 与 proposal tree 都能转成 EvidenceRef
  现有 publication/proposal 行为不变
```

| P3 | Exact contract duplicate guard | 同契约能力应阻断 | 已完成 | fingerprint guard in CI | 待定 |
