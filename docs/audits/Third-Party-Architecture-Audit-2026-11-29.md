# SciPal 第三方架构审计表

> 日期：2026-11-29
> 基线：`dev@e8f567a`
> 来源：第三方架构级建议 + 本仓库只读审计
> 性质：架构审计；不是代码级审计
> 原则：先审计、再冻结范围、再修；不把“声明”当“事实”

## 1. 审计结论

```text
方向正确
但“SQLite -> PG-only 已完成”不成立
Definition of Ready for Bio Agent 未满足
Bio Agent 暂不能开工
```

## 1.1 P1 审计结果

```text
W1.1 findings=32
  cross-domain/route=17
  same-domain unqualified=15

W1.2 route files with SQL=7
  SQL statements=31
```

报告：

```text
docs/audits/W1.1-Cross-Schema-Writes.md
docs/audits/W1.2-Route-SQL.md
```

## 2. W1 边界审计

| ID | 项目 | 状态 | 证据 | 处置 |
|---|---|---|---|---|
| W1.1 | 跨 schema 写入扫描 | 报告完成，违规未清零 | 扫描 32 findings：17 跨域/route，15 同域未限定 schema | P1 报告完成；修复另开切片 |
| W1.2 | route SQL 收编 | 清单完成，存量未清 | 7 个 route 文件、31 条 SQL 常量（含 execute 包装共 61 处模式命中） | P1 清单完成；按 route family 切片 |
| W1.3 | SQLite 残留清理 | 盘点完成，清理未完成 | 运行时 184 refs / 22 imports；`install_sqlite_guard()` 已接 app factory | P2 报告完成；清理需按 review 模块切片 |

### W1.1 缺口

```text
现有 guard 只覆盖 legacy 表名
不覆盖 claims / publication / arbitration / harness / public 五域
不区分“本域写”和“跨域写”
不检查 route 层裸写
```

### W1.2 缺口

```text
route 仍有 SELECT / INSERT / UPDATE / DELETE / execute
不是“抽查”，是明确存量
不能用一个 PR 全改；必须按 route family 切片
```

### W1.3 缺口

```text
运行时服务可能是 PG-only
但 build_db / scripts / tests 仍有 SQLite
“全库零 SQLite”与“运行时不使用 SQLite”是两件事
```

## 3. W2 契约补全

| ID | 项目 | 状态 | 证据 | 处置 |
|---|---|---|---|---|
| W2.1 | Agent 插件契约成文 | 文档完成，待人类批准 | `docs/contracts/agent-plugin-contract.md` v1.0 | P2 文档完成；随 PR 批准 |
| W2.2 | 证据锚点扩展 | 未完成 | `EvidenceRef` 只允许 `literature`/`code`；anchor 只有 char/line | P3 先契约，migration 单独批准 |
| W2.3 | 渲染器契约 | 未完成 | 无 `renderer-contract.md`；只有 pdf/renditions 实现 | P3 契约 + 差异登记 |

### W2.2 关键判断

这不是“加字段”：

```text
EvidenceRef 契约
claims schema
序列化/反序列化
旧锚点兼容
Harness 断言
```

必须单独 migration + 单独批准，不能混在 W2.1。

## 4. W3 治理补漏

| ID | 项目 | 状态 | 证据 | 处置 |
|---|---|---|---|---|
| W3.1 | Harness 核心回路覆盖 | 低覆盖 | `baselines.py` 只有 3 条 fixture baseline；H1/H2/H4/H5、scope/publication gate 未覆盖 | P3 覆盖矩阵 |
| W3.2 | HITL 超时语义 | 部分完成 | `scheduler/hitl.py` 只有状态迁移；无 timeout/默认拒绝/提醒/风险分级 | P3 语义文档 + 测试 |
| W3.3 | audit_events 回放 | 未完成 | 只有 `governance/audit.py` 写入点；无三类操作回放报告 | P3 回放报告 |

## 5. Definition of Ready

| 条件 | 状态 |
|---|---|
| 跨 schema 写入零违规 | 未审计 |
| route SQL 收编完成 | 未完成 |
| 插件契约成文并批准 | 部分 |
| 证据锚点扩展完成 | 未开始 |
| SQLite 残留清理 | 未完成 |
| 渲染器契约 | 未完成 |
| Harness 覆盖 | 低 |
| HITL 超时语义 | 部分 |
| audit 回放 | 未完成 |

结论：

```text
Bio Agent 现在不能动工
P0-P3 bio gate 不能替代 W1-W3
```

## 6. 执行顺序

### P0 范围冻结

```text
SQLite 三分：运行时 / build_db / tests
W1.1 扫描口径：五域 + 写入 API + 豁免
W2.2 是否本轮做 migration：建议先契约，不 migration
```

### P1 审计先行

```text
W1.1 cross_schema_write_guard.py + 报告
W1.2 route_sql_audit.py + 收编清单
只出报告，不修业务
```

### P2 清理与契约

```text
W1.3 按 P0 范围清残留
  -> 已完成运行时盘点：184 refs / 22 imports
  -> 已接 install_sqlite_guard 到 app factory
  -> 清理未完成，按 review 模块切片

W2.1 正式 Agent 插件契约
  -> docs/contracts/agent-plugin-contract.md
```

W1.3 报告：

```text
docs/audits/W1.3-SQLite-Inventory.md
```

### P3 补断言与语义

```text
W2.2 锚点契约（migration 单独 PR）
W2.3 渲染器契约
W3.1 覆盖矩阵
W3.2 HITL 超时语义
W3.3 audit 回放报告
```

## 7. 不做

```text
不把 2,584 处 SQLite 一次清空
不把 61 处 route SQL 一次改完
不在 W1 未完成时接真实 bio agent
不把 fixture baseline 当真实 DB 覆盖
```
