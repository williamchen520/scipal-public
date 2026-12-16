# 冷启动验证记录（2026-12-16）

> 类型：**fresh worktree 机械验证**（同一模型、同一会话之外的干净工作树）。  
> 不是独立模型/人类冷启动；真正的“换模型/换人”测试仍待执行。  
> 分支：`chore/handover-hardening`，提交：`4eacb6b1`。

## 1. 环境

```text
worktree: C:\Users\chenwei\AppData\Local\Temp\scipal_cold_start
base: chore/handover-hardening @ 4eacb6b1
python: D:\sciPal\venv_sciPal_py312\Scripts\python.exe
数据库：
  - 本地环境文件 G:\sciPal_deploy\deploy\.env（未入库、未打印密钥）
  - SCIPAL_PG_DEV_OWNER_DSN -> scipal_dev（有 CREATE 权限）
```

## 2. 验证结果

| 检查 | 结果 |
|---|---|
| 新 worktree 中 `tests.test_tool_inspector tests.test_tool_inspection_memory` | **15 tests OK** |
| `scripts/validate_arch.py` | `json_routes=463 app_routes=463 OK` |
| `scripts/migration_status.py --check` | `migrations=128 errors=0 OK` |
| `scripts/generate_all.py --check` | `OK（5 artifacts）` |
| `tests.test_phase0_migration` | 4 tests OK（含 `sql_guard` 标记剥离） |
| 使用原始 `127_bio_tool_inspection_memory.sql` 经修复后的 runner 执行 `scipal_dev` | `applied`；2 表 / 5 索引 / grants 验证通过 |

## 3. 通过项

- 新 worktree 不依赖旧会话的临时文件即可找到 `HANDOVER.md`、`.dsh_rules`、`AGENTS.md`、计划与 schema 报告。
- 交接文档里的最短验证命令可执行。
- 迁移 runner 已能处理 `# sql_guard: allow-file` 头注释；之前需要临时清理 SQL 的缺口已补。
- 生成物与架构路由一致，validate_arch 通过。

## 4. 未通过 / 未验证

- 未执行独立模型/人类的 10 分钟冷启动任务演练（需要新上下文/另一执行者）。
- 未在 `scipal_core` 执行 migration：当前应用 DSN 无 `scipal_core.public` CREATE 权限。
- 全量 unittest 仍存在已知基线：`SCIPAL_CORE_DSN is not configured` 相关 8 errors + `test_rag_control` manifest `4 != 3` failure；不是本轮回归。

## 5. 下一步

1. 用另一个模型/新会话按 [COLD_START_CHECKLIST.md](COLD_START_CHECKLIST.md) 做一次独立演练，记录耗时与人工介入。
2. 准备有 DDL 权限的 owner/superuser DSN 后再执行 `scipal_core` migration。
3. 单独排查 `test_rag_control` manifest count 4 vs 3 的预存差异。
