# ProposalApproved Event Assessment（M2b 预研）

日期：2026-11-27
范围：ViewpointPublisher 同步端口是否升级为 ProposalApproved 异步事件
结论：**当前不做；保持同步端口**

## 1. 当前实现

```text
batch approve
  -> claim_proposals UPDATE approved
  -> publication.publish_viewpoint
       -> publication.viewpoint_entries
       -> publication.viewpoint_outbox
  -> proposal_audit
  -> audit_events
  -> COMMIT
```

特点：

```text
同一事务
同步返回 viewpoint_id
proposal.approved_viewpoint_id 立即可用
失败则整条 approve 回滚
```

## 2. 事件方案

```text
batch approve
  -> claim_proposals UPDATE approved
  -> proposal_outbox INSERT ProposalApproved
  -> COMMIT

worker
  -> consume ProposalApproved
  -> publication.publish_viewpoint
  -> proposal.approved_viewpoint_id = ...
```

## 3. 对比

| 维度 | 同步端口 | 异步事件 |
|---|---|---|
| 一致性 | 强一致 | 最终一致 |
| UI | 立即有 viewpoint | 需轮询/占位 |
| 失败恢复 | 整条回滚 | 事件重试 |
| 多消费者 | 需改代码 | 自然扩展 |
| 幂等 | 单事务天然 | 需 event_id 去重 |
| 运维 | 简单 | 需要 worker/积压监控 |
| 测试 | 简单 | 需 eventual 测试 |

## 4. 当前判断

```text
单人系统
只有一个消费者（viewpoint index）
approve 需要同步返回
没有跨服务部署
```

结论：

```text
异步收益不足
同步端口已经消除跨上下文写表
暂不升级
```

## 5. 触发条件

出现任一条件再评估：

```text
1. 出现第二个 ProposalApproved 消费者
2. Publication 需要独立部署
3. viewpoint 写入成为 approve 的稳定性瓶颈
4. 需要事件回放/审计重建
```

## 6. 若未来实施

```text
proposal_outbox
  event_id, proposal_id, event_type, payload, status, attempts, lease_until

API
  approve 返回 viewpoint_status=pending
  GET /proposals/<id> 返回 viewpoint_status

worker
  SKIP LOCKED + lease + retry
  publish_viewpoint 幂等
  approved_viewpoint_id 后置更新

测试
  重复事件只产生一个 viewpoint
  失败重试不改变 proposal approved 状态
```

## 7. 结论

```text
M2b 暂缓，不写代码
保留同步 ViewpointPublisher
等真实多消费者/部署需求出现再升级
```
