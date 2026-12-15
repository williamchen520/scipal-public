# E6 计划表：Support Access + Audit

> 阶段：E6  
> 状态：已完成  
> 依赖：E5  
> 解冻：2026-12-15 T-001 Phase 2

---

## 1. 目标

```text
break-glass
双人审批
限时
全审计
```

---

## 2. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| D6-1 | 权限 | 平台支持访问需要 platform.tenant.manage |
| D6-2 | 审批 | 两个不同的 approver；requester 不能审批 |
| D6-3 | 期限 | 默认 30 分钟，最大 60 分钟 |
| D6-4 | 范围 | v1 只允许 read |
| D6-5 | 审计 | request/approve/deny/active/expired 都写 auditt_events |

---

## 3. 任务表

| 子任务 | 内容 | 产物 | 验收 |
|---|---|---|---|
| E6.1 | grant/approval 表 | `deploy/sql/111_support_access.sql` | 存在 |
| E6.2 | 申请服务 | `services/tenancy/support_access.py` | 权限/理由/期限 |
| E6.3 | 双人审批 | 同上 | 两个独立 approver |
| E6.4 | 过期/拒绝 | 同上 | 过期不可批准 |
| E6.5 | 审计 | 同上 | audit_events |
| E6.6 | 单测 | `tests/test_support_access.py` | 7 passed |
| E6.7 | 文档 | 本文件 + JSON | 一致 |

---

## 4. 不在 E6 范围

```text
E7 ImportSession
E8 quota / delete / migration
C-001 CodeRAG
生产 support 路由/UI
```

---

## 5. 验收结果

```text
7 tests passed
```

## 6. 验收

```text
1. 非平台权限拒绝申请
2. requester 不能审批自己
3. 两个不同 approver 后 active
4. deny 后 denied
5. 过期后 expired 且不可批准
6. request/approve/deny/active/expired 写 audit
7. 单测通过
```
