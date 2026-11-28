# 租户/CodeRAG 冻结登记表

> 日期：2026-11-16  
> 目的：区分两份“冻结”，避免把 N1 误当多租户阶段  
> 结论：两份都保留，不合并为一份

---

## 1. 两份冻结是什么

| ID | 名称 | 范围 | 状态 |
|---|---|---|---|
| T-001 | 租户联邦 Phase 2 | 平台级 E3–E8 | frozen |
| C-001 | CodeRAG 多租户/绝对零跨库 | codeRAG 服务 | frozen |

不是重复：

```text
T-001 管整个产品的 tenant-ready / 多租户控制面
C-001 只管 codeRAG 的跨库 authz 例外
```

---

## 2. T-001：租户联邦 Phase 2

文档：

```text
docs/plans/tenant-federation/00-execution-plan.md
docs/plans/tenant-federation/DECISION-single-tenant-first.md
```

已完成：

```text
E0 capability/scope
E1 federation catalog
E2 tenant provisioning（demo）
S0 TenantContext 单租户优先
```

冻结：

```text
E3 tenant connector
E4 gateway scope
E5 tenant→tenant 拒绝测试
E6 support access/audit
E7 ImportSession 接租户
E8 配额/删除/迁移
```

当前交付：

```text
tenant-ready 单租户
一个 tenant + main
不做 tenant→tenant
```

### 注意：N1 不是多租户阶段

```text
N1 = 单租户的“审查与发布门禁”
N0 导入管线 -> N1 Review/Publish -> N2 Watch
```

N1 状态：

```text
done
```

它和 T-001 的 E3–E8 冻结无关。

---

## 3. C-001：CodeRAG 多租户冻结

文档：

```text
docs/architecture/CodeRAG-multitenancy-freeze.md
```

决定：

```text
不做绝对零跨库
code-api 保留只读 core.libraries
只拿 library_id / workspace_id
```

解冻条件：

```text
对外多租户
合规零跨库凭据
code-api 外包/托管
跨 workspace 事件
DB 物理审计边界
```

解冻后：

```text
code_rag.library_workspaces
双写/outbox
authz 改读 code DB
对账
移除 core DSN
```

---

## 4. 关系

```text
T-001 是平台级冻结
C-001 是 CodeRAG 级冻结

T-001 解冻时，C-001 必须一起复审
C-001 解冻不必等 T-001
```

---

## 5. 不要忘的检查

```text
[ ] 新功能是否绕过 workspace？
[ ] code-api 是否又拿到多余 DSN？
[ ] 是否把 N1 说成多租户阶段？
[ ] 是否把 C-001 当成 T-001 的替代？
[ ] 解冻时是否先更新本登记表？
```

---

## 6. 相关

- `docs/plans/tenant-federation/00-execution-plan.md`
- `docs/plans/tenant-federation/DECISION-single-tenant-first.md`
- `docs/plans/single-tenant/00-execution-plan.md`
- `docs/plans/single-tenant/N1-review-publish.md`
- `docs/architecture/CodeRAG-multitenancy-freeze.md`
