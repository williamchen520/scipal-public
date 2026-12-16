# 冷启动验证记录（2026-12-16）

> 类型：**fresh worktree 机械验证**（同一模型、同一会话之外的干净工作树）。  
> 另有独立上下文的只读交接审计（见第 6 节）；真正的“换模型/换人完成一次小改动”的完整演练仍待执行。  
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
| `scripts/generate_all.py --check` | `OK（6 artifacts，含 routes）` |
| `tests.test_phase0_migration` | 4 tests OK（含 `sql_guard` 标记剥离） |
| 使用原始 `127_bio_tool_inspection_memory.sql` 经修复后的 runner 执行 `scipal_dev` | `applied`；2 表 / 5 索引 / grants 验证通过 |

## 3. 通过项

- 新 worktree 不依赖旧会话的临时文件即可找到 `HANDOVER.md`、`.dsh_rules`、`AGENTS.md`、计划与 schema 报告。
- 交接文档里的最短验证命令可执行。
- 迁移 runner 已能处理 `# sql_guard: allow-file` 头注释；之前需要临时清理 SQL 的缺口已补。
- 生成物与架构路由一致，validate_arch 通过。

## 4. 未通过 / 未验证

- 未执行独立模型/人类的 10 分钟冷启动任务演练（需要新上下文/另一执行者）。
- `scipal_core` 已于 2026-12-16 通过容器超级用户 `scipal` 执行 127 migration 并验证；应用 DSN 仍无 `scipal_core.public` CREATE 权限。
- 全量 unittest 仍存在已知基线：`SCIPAL_CORE_DSN is not configured` 相关 8 errors + `test_rag_control` manifest `4 != 3` failure；不是本轮回归。

## 5. 下一步

1. 用另一个模型/新会话按 [COLD_START_CHECKLIST.md](COLD_START_CHECKLIST.md) 做一次独立演练，记录耗时与人工介入。
2. 单独排查 `test_rag_control` manifest count 4 vs 3 的预存差异。
3. 完成独立模型/人类的一次实际小改动冷启动演练。

## 6. 独立上下文只读交接审计（2026-12-16）

- 执行者：全新上下文的子代理 `handover-auditor`，只读仓库，不修改文件、不写数据库。
- 阅读文件：HANDOVER、ENVIRONMENT、COLD_START_CHECKLIST/RECORD、`.dsh_rules`、`AGENTS.md`、ARCHITECTURE 相关段、计划/schema/Worklog、`routes/bio.py`、`services/runtime/tool_inspection_memory.py`、相关测试、`validate_arch.py`、`export_routes.py`、`generate_all.py`、CI workflow、contract/spec 等；约 20 次只读工具调用，会话时钟约 3–4 分钟。
- 审计结论：能快速定位主线和目标模块，但发现以下文档/门禁缺口，本轮已修复或记录：
  1. `HANDOVER.md` 的 `github/dev` commit 过期（030d41f2 → 9a03c413），已更新为“以上次更新为准，后续看 git log”。
  2. 计划/Worklog 仍写“未暴露 HTTP 端点/待评审”，已更新为已合并、6 个端点已实现、127 在 `scipal_dev` 已执行。
  3. `docs/architecture/generated/routes.json` 没有 tool-inspections 路由（count=367），而 ARCHITECTURE 为 449 endpoints / 463 rule+method；已修复 `scripts/export_routes.py`（`--check` 校验磁盘 manifest 新鲜度）并把 routes 步骤加入 `scripts/generate_all.py`，重新生成 routes.json/md（463 route+method）。
  4. 冷启动清单缺少 `export_routes.py --check`，已补；并注明阅读链包含 `.dsh_rules`、`AGENTS.md`、`ARCHITECTURE.json`。
  5. `ENVIRONMENT.md` 绑定单机路径；已注明换机器/新 worktree 时改用实际环境文件或环境变量，并列出 8 个 `SCIPAL_CORE_DSN` baseline 错误的具体测试类。
- `AGENTS.md` 中历史技术栈描述（SQLite/ChromaDB/原生 JS）已在后续修复分支改为 PostgreSQL/pgvector + Vue。
