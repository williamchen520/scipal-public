# Sci-Pal 交接状态卡（Handover）

> 更新日期：2026-12-16  
> 当前版本：V33.97  
> 远端主开发分支：`github/dev`（本卡上次更新时 `9a03c413`；后续提交以 `git log` 为准）  
> 用途：新上下文 / 新模型 / 新同学在不通读全仓的前提下，10 分钟内恢复开发，不依赖旧会话记忆。

## 1. 先读这些（按顺序）

1. [`.dsh_rules`](.dsh_rules) — 最高优先级协作规则、红线、变更分级、审批与合并门禁。
2. [`AGENTS.md`](AGENTS.md) — 项目结构、技术栈、开发约定。
3. [`ARCHITECTURE.json`](ARCHITECTURE.json) — 路由、端点、依赖的架构事实源（**只读**，修改前必须先提案并获人类“批准修改”）。
4. [计划表](docs/plans/2026-12-16-fluxmem-inspector-arbitration-plan.md) — 本次 FluxMem 借鉴的 M1/M2/M3 里程碑与验收。
5. [Schema 影响报告](docs/architecture/schema-impact-tool-inspection-memory-2026-12-16.md) — 新表、状态、数据流、迁移与回滚边界。
6. [Worklog](worklogs/2026-12-16-tool-inspector-memory.md) — 本次改动、证据、风险、未完成项。

## 2. 当前状态（一句话）

ToolInspector 已从“一次性 draft”扩展为 **语义 / 情景 / 程序**三层巡检记忆，并提供 episode 查询、失败归因 feedback、候选 skill 提议与人工审批端点；裁决与 ToolContract 审批权仍由现有状态机和人类持有。

### 已完成（M1 / M2 已合并；M3.1–M3.4 已实现）

- M1：`ToolInspector.inspect` 输出 `inspection.memory`，四个此前为空的字段接上 provenance。
- M2：新增 `services/runtime/tool_inspection_memory.py` 与 `127_bio_tool_inspection_memory.sql`：
  - `bio_tool_inspection_episodes`
  - `bio_tool_inspection_skills`
  - failure cause 枚举、candidate → approved/rejected 版本化、dependency hash → stale。
- 6 个 bio HTTP 端点（feedback / skill review 强制 `require_human_action()`）：
  - `GET /api/bio/tool-inspections/episodes`
  - `GET /api/bio/tool-inspections/episodes/<episode_id>`
  - `POST /api/bio/tool-inspections/episodes/<episode_id>/feedback`
  - `GET /api/bio/tool-inspections/skills`
  - `POST /api/bio/tool-inspections/skills`
  - `POST /api/bio/tool-inspections/skills/<skill_id>/<int:version>/review`
- `ARCHITECTURE.json` 已按人类“批准修改”更新；合并提交 `[APPROVED_BY_HUMAN]`。
- 本地测试库 `scipal_dev` 与本地应用库 `scipal_core` 均已实际执行 127 migration；`scipal_core` 通过容器超级用户执行（应用 DSN 无 CREATE 权限）。
- M3.1–M3.4：`inspection_memory_consolidation.py`（离线候选 skill + 回放指标）、`arbitration/precedents.py`（只读先例）、`ArbitrationFeedback.cause` + 迁移 128；迁移 108 → 128 已应用到本地 `scipal_core`。

### 未完成 / 待决策

- M3.5（P2）：真实历史 sample 的回放评估与人类评审；当前还没有 sample。
- M3.3 先例查询审计事件已接入：`PostgresArbitrationStore.append_precedent_audit` 写 `public.audit_events`（aggregate_type=`arbitration_precedent_query`，仅 advisory 查询记录，不写证据立场）。
- 127/108/128 migration 均在 `scipal_core` 通过容器超级用户 `scipal` 执行并验证（应用 DSN 仍无 CREATE 权限）。
- 本机旧 `dev` 分支曾与 `github/dev` 分叉（`f35a2791`），不要盲 reset；新工作从 `github/dev` 切分支。

## 3. 最短验证路径

```powershell
cd D:\sciPal
.\venv_sciPal_py312\Scripts\python.exe -m unittest tests.test_tool_inspector tests.test_tool_inspection_memory -v
.\venv_sciPal_py312\Scripts\python.exe scripts\validate_arch.py
.\venv_sciPal_py312\Scripts\python.exe scripts\export_routes.py --check
.\venv_sciPal_py312\Scripts\python.exe scripts\migration_status.py --check
.\venv_sciPal_py312\Scripts\python.exe scripts\check_insert_idempotency.py
.\venv_sciPal_py312\Scripts\python.exe scripts\generate_all.py --check
```

当前已知基线（2026-12-16）：

```text
受影响测试（tool inspector + inspection memory）：15 tests OK
validate_arch：json_routes=463 app_routes=463 OK
migration_status --check：migrations=128 errors=0 OK
generate_all --check：OK（6 artifacts，含 routes）
全量 unittest：2426 tests；0 failure + 8 errors（均为环境/预存问题），68 skipped
  - 8 errors：SCIPAL_CORE_DSN is not configured（import/paper 测试）
- test_rag_control manifest 数量已更新为 4（工具文档 manifest 已加入）
```

## 4. 环境与本地数据库

- 本地环境文件（**不入库、不粘贴密钥**）：`G:\sciPal_deploy\deploy\.env`。
- 本地测试库：`scipal_dev`，可用 `SCIPAL_PG_DEV_OWNER_DSN`（有 CREATE 权限）。
- 应用库：`scipal_core`，当前可用 `scipal_core_app` 角色无 `public` 的 CREATE 权限（DDL 需用容器超级用户/owner DSN）。
- 详细 DSN 角色、迁移命令、注意事项见：[`docs/engineering/ENVIRONMENT.md`](docs/engineering/ENVIRONMENT.md)。

## 5. 协作红线（不要跳过）

```text
1. 改 ARCHITECTURE.json 前：先出拟修改 JSON + 原因 + 影响面，等人类原话“批准修改”。
2. 合并到 dev 前：等人类明确“批准合并”；不自行 merge / squash / rebase。
3. 研究裁决、claim 状态、证据关系不能由 AI 自动决定。
4. 涉及 schema / contract 变更按 Tier 2；净变更 > 300 行按 LARGE（Worklog + 专项评审）。
5. 不把 token / 密码 / DSN 写进代码、文档、测试或日志。
6. 不为了过门禁改断言、删测试、放宽阈值。
```

## 6. 冷启动/交接验证

按 [`docs/engineering/COLD_START_CHECKLIST.md`](docs/engineering/COLD_START_CHECKLIST.md) 执行：新 checkout + 新上下文只拿本状态卡和目标，完成一个最小变更并记录时间、误改和人工介入。只有通过这一步，才算把“可交接性”从设计目标变成可复现证据。

本次 fresh worktree 机械验证记录见 [`docs/engineering/COLD_START_RECORD-2026-12-16.md`](docs/engineering/COLD_START_RECORD-2026-12-16.md)（独立模型/人类完整变更演练仍待执行）。

独立上下文的只读交接审计（subagent `handover-auditor`，2026-12-16）已执行；发现与修复记录见同一文件。
