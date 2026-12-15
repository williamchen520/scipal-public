# CodeRAG 多租户冻结计划

> 日期：2026-11-16  
> 状态：**复评完成（2026-12-15）：继续冻结**（T-001 已解冻；C-001 不自动解冻）  
> 结论：当前不做绝对零跨库；保留只读 core authz 例外  
> 解冻条件与迁移步骤见下

---

## 1. 冻结决定

```text
当前形态：单人/内部系统
目标：workspace 正确，不是凭据洁癖
不做：绝对零跨库、多租户隔离改造
保留：workspace header、library authz、列表过滤
```

原因：

```text
code-api 只读 core.libraries
只拿 library_id / workspace_id
拿不到 auth/token/audit/corpus/其他库代码
```

绝对零跨库会把风险转移到：

```text
workspace 映射双写
映射过期
误拒/误放
对账任务
授权路径更难排查
```

---

## 2. 当前实现（必须记住）

| 项 | 现状 |
|---|---|
| 代码数据 | `scipal_code` |
| BM25 | `scipal_g0` |
| core registry | `scipal_core.libraries` |
| code-api core 权限 | `scipal_core_reader`，只 `SELECT libraries` |
| code-api 端口 | 只 expose 5010，不发布 host |
| 认证 | `X-SCIPAL-Internal-Token` |
| workspace | `X-SCIPAL-Workspace-Id` |
| 列表 | app 按 core registry workspace 过滤 |
| 单库访问 | `_library()` 校验 workspace + kind=code |

例外：

```text
code-api 的 authz 读 core.libraries
这是设计性最小权限读，不是零跨库
```

---

## 3. 解冻条件

满足任一才启动多租户隔离改造：

```text
1. 对外多租户服务
2. 合规要求进程零跨库凭据
3. code-api 外包/独立托管
4. 生产出现跨 workspace 事件
5. 需要按数据库做物理审计边界
```

不满足时：

```text
不启动
不提前双写
不提前迁移
```

---

## 4. 解冻后的迁移步骤

### 4.1 新增映射表

```sql
CREATE TABLE code_rag.library_workspaces (
  library_id text PRIMARY KEY,
  workspace_id text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  updated_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz
);
```

### 4.2 写入路径

```text
app 创建/更新/删除 code library
-> core transaction
-> 同步 code_rag.library_workspaces
```

优先：

```text
outbox/event
或 transactional dual-write + 对账
```

不要：

```text
只写一边
无版本号
无删除标记
```

### 4.3 authz 切换

```text
code_rag/authz.py
  优先读 code_rag.library_workspaces
  不再读 core.libraries
```

失败策略：

```text
映射缺失 -> 拒绝（fail-closed）
映射版本旧 -> 拒绝并告警
```

### 4.4 对账

```text
定时比对 core.libraries vs code_rag.library_workspaces
差异 -> 告警
自动修复只允许“补缺失/标删除”
```

### 4.5 移除 core DSN

```text
确认无读 core 代码
-> 从 code-api compose 移除 SCIPAL_CORE_DSN
-> 重建
```

---

## 5. 验收

```text
[ ] code-api env 无 core DSN
[ ] 跨 workspace list 为空
[ ] 跨 workspace search/tree/outline/context/answer 403
[ ] 删除库不可访问
[ ] 映射缺失 fail-closed
[ ] 映射版本冲突有告警
[ ] 对账任务有指标
[ ] 1313+ tests OK
```

---

## 6. 回滚

```text
feature flag: SCIPAL_CODE_AUTHZ_SOURCE=code_db|core
保留 core reader 一段时间
切换回 core 不需数据迁移
确认稳定后再删 core DSN
```

---

## 7. 当前不做

```text
不做绝对零跨库
不做 workspace 映射双写
不做多租户配额/计费
不做跨租户共享库
```

---

## 8. 相关

- `Tenant-Freeze-Register.md`
- `CodeRAG-isolation-audit.md`
- `CodeRAG-P0-execution-plan.md`
- `code_rag/authz.py`
- `routes/code_libraries.py`
- `deploy/docker-compose.yml`
