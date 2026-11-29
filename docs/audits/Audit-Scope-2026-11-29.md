# P0 审计范围冻结

> 日期：2026-11-29
> 关联：Third-Party-Architecture-Audit-2026-11-29.md
> 状态：Accepted for audit execution

## 1. SQLite 三分

| 范围 | 处理 | 验收 |
|---|---|---|
| `services/`、`routes/`、`mcp_server/` | 运行时必须 PG-only | 无 sqlite 连接/import |
| `build_db/` | 离线建库 legacy；可保留但标记 | 不参与运行时；文档标明 |
| `tests/`、`scripts/` | 分类：迁移或标记 legacy | 不再新增 sqlite 运行路径 |

禁止：

```text
用“build_db 是离线工具”掩盖运行时 sqlite
新增 sqlite 连接
```

## 2. W1.1 扫描口径

范围：

```text
services/
routes/
mcp_server/
agent_plugins/
```

不扫：

```text
tests/
scripts/
deploy/sql/
build_db/
```

写入识别：

```text
INSERT INTO / UPDATE / DELETE FROM / MERGE
schema.table
```

域归属：

```text
services/claims           -> claims
services/artifacts        -> publication
services/arbitration      -> arbitration
services/harness          -> harness
services/governance       -> public
services/db               -> platform
routes/                   -> route
```

豁免：

```text
本域写本域表
services/db 的连接/事务基础设施
显式 legacy 只读查询
```

豁免必须逐条登记，不能按目录整块豁免。

## 3. W1.2 收编口径

```text
先出清单，不直接改
按 route family 切片
每片行为保持
每片有测试
```

不接收：

```text
“路由简单，就留在路由”
“只是 SELECT，不算复杂 SQL”
```

SELECT 也登记；是否下沉按复杂度/复用/事务边界判断。

## 4. W2.2 锚点扩展

本轮只做：

```text
契约设计
兼容性说明
断言草案
```

不做：

```text
migration
生产写入
```

原因：

```text
EvidenceRef 是 claim/仲裁/Harness 的共同基础
先改 schema 会污染 W1 审计基线
```

## 5. W3 范围

```text
W3.1 只出覆盖矩阵，不补全所有断言
W3.2 只定语义 + 单测，不改 watch-cron 调度
W3.3 只做现有 audit_events 回放，不新增表
```

## 6. 停止条件

```text
某任务引出 >500 行改动 -> 停下，拆 PR
需要改 schema -> 单独契约 + 人类批准
需要改核心仲裁/claim 状态机 -> 停下评审
```
