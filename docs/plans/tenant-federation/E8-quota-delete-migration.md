# E8 计划表：Quota / Delete / Migration

> 阶段：E8  
> 状态：已完成 v1（控制面）  
> 依赖：E7  
> 解冻：2026-12-15 T-001 Phase 2

---

## 1. 目标

```text
tenant quota 配置
delete / migrate 生命周期计划
disable 租户标记
不默认执行破坏性 DROP
```

---

## 2. 决策

| 编号 | 决策 | 结论 |
|---|---|---|
| D8-1 | quota | 配置 max artifacts / bytes / concurrent runs |
| D8-2 | delete | 先生成计划，再 disable，不自动 DROP |
| D8-3 | migrate | 先生成计划，目标必须明确 |
| D8-4 | 权限 | platform.tenant.manage |
| D8-5 | 审计 | quota / plan / disable 写 audit_events |

---

## 3. 任务表

| 子任务 | 内容 | 产物 | 验收 |
|---|---|---|---|
| E8.1 | quota 表/服务 | `services/tenancy/lifecycle.py` | 设置/读取 |
| E8.2 | migration 计划 | 同上 | 计划落库 |
| E8.3 | delete 计划 + disable | 同上 | 不自动 DROP |
| E8.4 | 单测 | `tests/test_tenant_lifecycle.py` | 通过 |
| E8.5 | 文档 | 本文件 + JSON | 一致 |

---

## 4. 不在 E8 v1 范围

```text
actual DROP DATABASE / DROP SCHEMA
automatic data migration / dual write
backup / restore orchestration
quota enforcement on every write path（当前只提供 quota_allows）
support UI
C-001 CodeRAG
```

---

## 5. 验收结果

```text
5 tests passed
```

## 6. 验收

```text
1. 非平台权限拒绝
2. 负 quota 拒绝
3. delete / migrate 计划落库
4. migrate 缺 target 拒绝
5. disable 只改状态，不 DROP
6. quota_allows 边界正确
7. 单测通过
```
