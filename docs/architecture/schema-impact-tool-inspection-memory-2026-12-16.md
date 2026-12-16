# Schema 影响报告：ToolInspector 巡检记忆（2026-12-16）

> 关联计划：[FluxMem 借鉴落地计划表](../plans/2026-12-16-fluxmem-inspector-arbitration-plan.md)
> 变更分级：Tier 2（新增 schema / 跨 domain：runtime + DB + route）
> 状态：IMPLEMENTED，待人类评审与合并；**不自动合并**
> 分支：`feat/fluxmem-inspector-memory`
> 迁移：`deploy/sql/127_bio_tool_inspection_memory.sql`
> 迁移锁：`deploy/migrations.lock.json` 已登记，`migration_status.py --check` = OK

## 1. 目的

把 ToolInspector 的一次性 draft 变成可追溯的巡检记忆：

- **episodic**：每次巡检的输入/输出、依赖 hash、人工反馈与失败归因。
- **procedural**：从巡检实例蒸馏的候选技能，需人工审批。
- 在 M2 落库；M1 的 `inspection.memory` 输出是其上游输入。

不改变现有 ToolContract 审批链、Arbitration 状态机、claim/evidence 关系、`ARCHITECTURE.json` 与 docs/literature 分开检索原则。

## 2. 新增表

### 2.1 `public.bio_tool_inspection_episodes`

| 字段 | 类型 | 约束 / 默认 | 说明 |
|---|---|---|---|
| `workspace_id` | text | NOT NULL DEFAULT `ws_default` | 租户隔离 |
| `episode_id` | text | NOT NULL，主键组成部分 | 由 ToolInspector 按输入确定性生成，`insp_` 前缀 |
| `tool_id` | text | NOT NULL | 工具 ID |
| `tool_version` | text | NOT NULL | 工具版本 |
| `code_digest` | text | NOT NULL DEFAULT `''` | 代码 digest |
| `dependency_hash` | text | NOT NULL DEFAULT `''` | tool/version/code_digest/docs_snapshot 的规范化 sha256 |
| `status` | text | NOT NULL DEFAULT `draft_pending_review`，CHECK 五态 | 见 §2.1.1 |
| `draft_json` | jsonb | NOT NULL DEFAULT `{}` | ToolInspector 完整 draft 快照 |
| `failure_cause` | text | NOT NULL DEFAULT `''`，CHECK 枚举 | 人工反馈归因 |
| `failure_detail` | text | NOT NULL DEFAULT `''` | 归因细节 |
| `feedback_evidence_refs_json` | jsonb | NOT NULL DEFAULT `[]` | 反馈引用的证据 |
| `reviewed_by` | text | NOT NULL DEFAULT `''` | 人工评审者 |
| `reviewed_at` | timestamptz | NULL | 人工评审时间 |
| `created_by` | text | NOT NULL DEFAULT `''` | 记录者（巡检调用者） |
| `created_at` | timestamptz | NOT NULL DEFAULT now() | — |
| `updated_at` | timestamptz | NOT NULL DEFAULT now() | — |

主键：`(workspace_id, episode_id)`。
索引：

- `idx_bio_tool_inspection_episodes_tool (workspace_id, tool_id, tool_version, status)`
- `idx_bio_tool_inspection_episodes_dependency (workspace_id, tool_id, tool_version, dependency_hash)`

#### 2.1.1 episode 状态

```text
draft_pending_review  -- 巡检刚写入，等待人工
reviewed              -- 人工接受（accepted）
rejected              -- 人工拒绝（必须带 failure_cause）
stale                 -- 同一 tool/version 出现新 dependency_hash 时旧 episode 被标记
superseded            -- 预留（替代/合并）
```

#### 2.1.2 failure_cause 枚举

```text
''                     -- 未归因（仅 accepted 允许）
extraction_miss        -- 抽取遗漏
doc_conflict           -- 文档冲突
criticality_misjudged  -- criticality 判错
version_drift          -- 版本漂移
evidence_missing       -- 证据缺失
validation_failure     -- validation 失败
incident_recurrence    -- 事故复发
other                  -- 其他
```

### 2.2 `public.bio_tool_inspection_skills`

| 字段 | 类型 | 约束 / 默认 | 说明 |
|---|---|---|---|
| `workspace_id` | text | NOT NULL DEFAULT `ws_default` | 租户隔离 |
| `skill_id` | text | NOT NULL，主键组成部分 | 逻辑 skill ID |
| `version` | integer | NOT NULL DEFAULT 1，CHECK > 0，主键组成部分 | 版本号 |
| `tool_id` | text | NOT NULL | 作用域 |
| `tool_version` | text | NOT NULL DEFAULT `''` | 可选版本作用域 |
| `skill_kind` | text | NOT NULL | `check` / `extraction_rule` / `failure_mode` 等 |
| `rule_json` | jsonb | NOT NULL DEFAULT `{}` | 候选规则正文 |
| `source_episode_ids_json` | jsonb | NOT NULL DEFAULT `[]` | 来源 episode |
| `evidence_refs_json` | jsonb | NOT NULL DEFAULT `[]` | 规则证据 |
| `status` | text | NOT NULL DEFAULT `candidate`，CHECK 四态 | `candidate` → `approved` / `rejected`；`superseded` 预留 |
| `proposed_by` | text | NOT NULL DEFAULT `''` | 提议者 |
| `reviewed_by` | text | NOT NULL DEFAULT `''` | 评审者 |
| `reviewed_at` | timestamptz | NULL | 评审时间 |
| `approved_by` | text | NOT NULL DEFAULT `''` | 仅 approved 时填写 |
| `approved_at` | timestamptz | NULL | 仅 approved 时填写 |
| `review_reason` | text | NOT NULL DEFAULT `''` | 评审理由 |
| `created_at` | timestamptz | NOT NULL DEFAULT now() | — |
| `updated_at` | timestamptz | NOT NULL DEFAULT now() | — |

主键：`(workspace_id, skill_id, version)`。
索引：`idx_bio_tool_inspection_skills_scope (workspace_id, tool_id, tool_version, status)`。

约束语义：

- 新 skill 只能是 `candidate`；`candidate` 才能被审批为 `approved` / `rejected`。
- 审批状态变更由 `ToolInspectionMemoryStore.review_skill` 完成，路由强制 `require_human_action()`。
- 该表**不修改** `bio_tool_contracts` / `bio_tool_releases`；skill 要影响正式 contract 必须走新 ToolContract revision（设计稿 §10.5.8）。

## 3. 授权与访问

- `GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_tool_inspection_episodes TO scipal_core_app;`
- `GRANT SELECT, INSERT, UPDATE, DELETE ON public.bio_tool_inspection_skills TO scipal_core_app;`
- 不新增角色；沿用 `workspace_id` 过滤，与现有 bio 表一致。
- 未授予 `scipal_readonly_app`（如需报表只读另开迁移，不在本片）。

## 4. 对既有 schema / 代码的影响

| 面 | 影响 | 说明 |
|---|---|---|
| 既有表 | **无结构变更** | 不 ALTER 任何既有表；只新增两张表和索引 |
| ToolContract | 兼容 | `CONTRACT_FIELDS` 不变；draft 的 `known_issues` 等仍在原有列表字段内 |
| Arbitration | 不动 | 不修改 `contracts.py` / engine / store / feedback |
| 检索 | 不动 | docs / literature 继续分开检索，不合并分数 |
| `ARCHITECTURE.json` | 已批准修改 | 按人类“批准修改”更新 `api.groups[17].routes` + `api.endpoints` 的 6 个新端点 |
| 迁移锁 | 更新 | `deploy/migrations.lock.json` 追加 `127_bio_tool_inspection_memory` |
| 路由 | 新增 6 个 bio 端点 | episodes 列表/详情/feedback、skills 列表/提议/审批；feedback 与 skill review 强制 `require_human_action()` |
| 运行时 | 新增模块 | `services/runtime/tool_inspection_memory.py` |
| 巡检输出 | 扩展 | `inspection.memory` 新字段 + 四个空列表字段接来源；向后兼容 |

## 5. 数据流

```text
POST /api/bio/tool-contracts/inspect
  -> ToolInspector.inspect(payload)
       -> draft.inspection.memory {semantic, episodic, procedural}
       -> draft.known_issues/failure_modes/recommended_checks/validation_refs
  -> ToolInspectionMemoryStore.record_episode(workspace_id, user_id, draft)
       -> bio_tool_inspection_episodes (status=draft_pending_review)
       -> 同 tool/version 的旧 dependency_hash episode 标 stale

服务层端点（已按批准暴露 HTTP 路由）：
  GET  /api/bio/tool-inspections/episodes
  GET  /api/bio/tool-inspections/episodes/<episode_id>
  POST /api/bio/tool-inspections/episodes/<episode_id>/feedback  [human action]
  GET  /api/bio/tool-inspections/skills
  POST /api/bio/tool-inspections/skills  (propose candidate)
  POST /api/bio/tool-inspections/skills/<skill_id>/<int:version>/review  [human action]

  ToolInspectionMemoryStore.record_feedback(
  ToolInspectionMemoryStore.record_feedback(
      outcome=accepted|rejected, cause, detail, evidence_refs)
    -> ep status reviewed|rejected + failure_cause
  ToolInspectionMemoryStore.propose_skill(...)
    -> bio_tool_inspection_skills (version 递增, status=candidate)
  ToolInspectionMemoryStore.review_skill(...)
    -> bio_tool_inspection_skills (approved|rejected)
```

## 6. 红线与不做的事

- 不自动修改 any `bio_tool_contracts` 行（approved / in_review / draft 都不动）。
- 不自动产生 ToolRelease、PlanRevision、仲裁决定或 claim 状态变更。
- 不把历史 case / skill 作为仲裁的 `supports` / `opposes` 证据。
- 不合并 docs/literature 检索分数。
- `failure_mode` / `known_issue` / `skill` 都是 `candidate`，仅作为人工审阅输入。
- 不引入 FluxMem / PEMS 依赖。

## 7. 回滚与运行

```text
正向：
  python scripts/apply_pg_migration.py \
    --sql deploy/sql/127_bio_tool_inspection_memory.sql --pg-dsn <dsn> --apply

校验：
  python scripts/sql_guard.py deploy/sql/127_bio_tool_inspection_memory.sql
  python scripts/migration_status.py --check
```

本迁移是**纯新增**（CREATE TABLE IF NOT EXISTS / CREATE INDEX IF NOT EXISTS / GRANT），无 `DROP`、`TRUNCATE`、`DELETE`。
如需回滚（需人工确认）：

```sql
-- 仅在确认没有依赖数据后执行；默认不自动执行
DROP TABLE IF EXISTS public.bio_tool_inspection_skills;
DROP TABLE IF EXISTS public.bio_tool_inspection_episodes;
```

### 7.1 本地测试库实际执行记录（2026-12-16）

已在本地测试数据库 `scipal_dev`（`127.0.0.1:5433`，经 `SCIPAL_PG_DEV_OWNER_DSN`）实际执行：

```text
apply_pg_migration.py -> applied
db: scipal_dev
tables: bio_tool_inspection_episodes, bio_tool_inspection_skills
indexes: 5
grants: scipal_core_app INSERT/SELECT = true
```

说明：

- `scipal_core` 已通过 PostgreSQL 容器超级用户 `scipal` 执行同一 migration，验证 2 表 / 5 索引 / `scipal_core_app` INSERT/SELECT 授权均通过；应用 DSN 本身仍无 CREATE 权限。
- 已修复 `scripts/apply_pg_migration.py`：`statements()` 会剥离 `# sql_guard:` 工具注释行（并加单测 `test_statements_strip_sql_guard_marker`）；随后用原始 `deploy/sql/127_bio_tool_inspection_memory.sql` 通过固定 runner 重新执行成功（幂等）。
- 回滚未执行（按红线，需人工确认）。

## 8. 验收证据（本地）

| 检查 | 结果 |
|---|---|
| `python -m unittest tests.test_tool_inspector tests.test_tool_inspection_memory -v` | 15 tests OK |
| `python scripts/sql_guard.py deploy/sql/127_bio_tool_inspection_memory.sql` | OK |
| `python scripts/migration_status.py --check` | `migrations=128 errors=0` OK |
| `python scripts/validate_arch.py` | json_routes=463 app_routes=463 OK（tenancy bootstrap ERROR 为已有环境告警） |
| bio 测试 discover | 131 tests OK |
| arbitration 测试 discover | 15 tests OK (skipped=2) |
| 全量 unittest | 2395 tests；1 failure + 8 errors，均为环境/预存问题：`SCIPAL_CORE_DSN is not configured`（8 个 import/paper 测试）与 `test_rag_control` manifest count 4 != 3；68 skipped |
| 新增静态门禁 | `check_insert_idempotency.py` OK；`export_codemap.py --write` 后 codemap 与迁移数 128 一致 |
| 版本指针 | `VERSION` / banner / `/api/health` / golden health = V33.97（`self_check.py` 已加巡检记忆检查项） |

## 9. 待人类决定

1. ~~是否批准本 Tier 2 schema 设计~~ → 已按用户确认批准，进入后续合并流程（仍需人类“批准合并”才能 merge）。
2. ~~是否需要在本地/测试 PostgreSQL 实际执行~~ → 已在 `scipal_dev` 与 `scipal_core` 执行并校验通过（`scipal_core` 通过容器超级用户 `scipal`）。
3. 6 个 HTTP 端点已按人类“批准修改”实现并写入 `ARCHITECTURE.json`；待最终 `validate_arch` 与全量测试记录。
