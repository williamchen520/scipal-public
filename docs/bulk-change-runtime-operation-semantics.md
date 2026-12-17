# Bulk Change Approval — Runtime Operation Semantics

[BULK_CHANGE_APPROVED]

- 批准来源：本会话人类用户，2026-12-17
- 范围：P0.21 effect 声明、P0.22 Operation/idempotency 存储、P0.23 worker retry 分类
- PRE-002 报告：643 effective lines
- PR 状态：Pending Review；不自动合并

## 人工复核点

```text
ToolContract / AgentManifest effect 字段
129_runtime_operations migration
OperationRegistry 的 unique key / request_hash 冲突语义
worker transient / permanent / unknown_outcome 分类
```
