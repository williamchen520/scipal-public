# C-001 CodeRAG 复评（2026-12-15）

> 状态：复评完成  
> 结论：**继续冻结，不启动 CodeRAG 多租户迁移**  
> 关联：`CodeRAG-multitenancy-freeze.md`、`Tenant-Freeze-Register.md`、`CodeRAG-isolation-audit.md`

## 1. 复评方法

```text
检查当前代码路径
检查 schema / compose / env
检查冻结条件
检查是否存在跨 workspace 事故或合规依据
```

复评不把“T-001 已解冻”直接当作 C-001 解冻依据。

## 2. 当前实现证据

| 项 | 现状 |
|---|---|
| 代码数据 | `scipal_code.code_rag` |
| BM25 | `scipal_g0` |
| core registry | `public.libraries` |
| code-api authz | `code_rag/authz.py` 读取 `core.libraries` |
| code-api core DSN | `deploy/docker-compose.yml` 仍注入 `SCIPAL_CORE_DSN` |
| library workspace mapping | `code_rag.library_workspaces` 不存在 |
| 双写/outbox | 不存在 |
| 对账/backfill | 未实现 |
| 跨 workspace 事件证据 | 仓库内未发现 |

关键代码：

```text
code_rag/authz.py
  _core_dsn()
  library_workspace()
  authorize_library()

deploy/docker-compose.yml
  code-api.environment.SCIPAL_CORE_DSN
```

## 3. 冻结条件核对

冻结文件允许“满足任一条件”后启动 C-001：

| 条件 | 本次判定 | 说明 |
|---|---|---|
| 对外多租户服务 | 部分满足 | T-001 Phase 2 已启动，但 code-api 仍是内部 compose 服务，未确认对外独立托管 |
| 合规要求进程零跨库凭据 | 不满足 | 没有合规结论或审计要求 |
| code-api 外包/独立托管 | 不满足 | 当前仍是同一 `scipal-app` 镜像 + compose |
| 生产出现跨 workspace 事件 | 不满足 | 没有事件、告警或审计证据 |
| 需要按数据库做物理审计边界 | 不满足 | 当前没有该要求 |

主要阻塞：

```text
C-001 的启动条件不是“多租户意图”，而是外部托管/合规/实际跨库风险。
当前没有证据证明这些条件成立。
```

## 4. 复评结论

```text
C-001 继续冻结
不新增 library_workspaces
不移除 SCIPAL_CORE_DSN
不做双写/outbox/backfill
不做绝对零跨库
```

原因：

```text
1. 现有 code-api 只读 core.libraries 是最小权限 authz，不是任意跨库读取
2. 没有实际跨 workspace 事故或合规要求
3. 提前做映射表和双写会把风险从“可审计读取”转移到“映射不一致”
4. 当前改造收益不足以覆盖迁移/对账/回滚成本
```

## 5. 何时重新打开

满足任一：

```text
1. 正式对外多租户托管服务
2. 合规明确要求代码检索进程零 core 凭据
3. code-api 独立外包/托管
4. 生产出现跨 workspace 事件
5. 需要按数据库做物理审计边界
```

重新打开后按冻结文件执行：

```text
code_rag.library_workspaces
backfill
authz 读 code DB
feature flag SCIPAL_CODE_AUTHZ_SOURCE
双写/outbox 或对账
移除 code-api 的 SCIPAL_CORE_DSN
```

## 6. 未做的验证

```text
没有在真实生产环境核对跨 workspace 日志
没有外部合规访谈
没有独立托管部署
```

本结论基于仓库代码、schema、compose 和现有文档，不代表对外部生产环境的独立审计。
