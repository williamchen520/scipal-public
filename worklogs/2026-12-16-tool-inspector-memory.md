# Worklog: ToolInspector 巡检记忆（FluxMem 借鉴）

> 日期：2026-12-16
> 分支：`feat/fluxmem-inspector-memory`
> 状态：Pending Review（[LARGE]，未合并）
> 关联计划：`docs/plans/2026-12-16-fluxmem-inspector-arbitration-plan.md`
> Schema 报告：`docs/architecture/schema-impact-tool-inspection-memory-2026-12-16.md`

## 1. 需求

按 FluxMem 的「语义 / 情景 / 程序」三层记忆与三阶段演化骨架，为 SciPal 的 ToolInspector / 仲裁系统做可审计的借鉴落地：

1. 先把 ToolInspector 的四个空列表字段（`known_issues`、`failure_modes`、`recommended_checks`、`validation_refs`）接上可追溯来源，并输出 `inspection.memory` 骨架（M1/P0）。
2. 增加巡检 episode 持久化、失败归因、候选 skill 版本化与依赖 stale 标记（M2）。
3. 为 M2 出 schema 影响报告。
4. 不改人审与裁决权分离：记忆只能是候选/建议，不能自动改 approved ToolContract / 仲裁结论。

## 2. 改动

```text
services/runtime/tool_inspector.py
  - inspection.memory: semantic / episodic / procedural 骨架
  - deterministic episode_id
  - known_issues / failure_modes / recommended_checks 的 provenance
  - payload 可选透传四个字段并标记来源

services/runtime/tool_inspection_memory.py
  - ToolInspectionMemoryStore:
      record_episode / get_episode / list_episodes
      record_feedback (accepted|rejected + failure_cause)
      propose_skill / list_skills / review_skill (candidate -> approved|rejected)
      dependency_hash + stale 旧 episode 标记

routes/bio.py
  - 现有 POST /api/bio/tool-contracts/inspect 在返回 draft 后写 episode
  - 未新增 HTTP 路由（遵守 ARCHITECTURE.json 只读）

deploy/sql/127_bio_tool_inspection_memory.sql
  - 新表 bio_tool_inspection_episodes / bio_tool_inspection_skills + 索引 + 授权

deploy/migrations.lock.json
  - 登记 127_bio_tool_inspection_memory

tests/test_tool_inspector.py
tests/test_tool_inspection_memory.py
  - M1 输出/来源/透传；M2 dependency_hash / failure cause / stale / inspect 落 episode

self_check.py
  - 新增检查 6.7（巡检记忆文件与 memory 骨架）

VERSION / api_server.py / routes/core.py / eval/golden/health.json
  - V33.97 版本指针
```

## 3. 证据

```text
tests.test_tool_inspector + tests.test_tool_inspection_memory: 11 tests OK
test_bio*.py discover: 131 tests OK
test_arbitration*.py discover: 15 tests OK (2 skipped)
validate_arch: json_routes=457 app_routes=457 OK
migration_status --check: migrations=128 errors=0 OK
sql_guard 127_bio_tool_inspection_memory.sql: OK
check_insert_idempotency.py: OK
full unittest: 2389 tests; 1 failure + 8 errors（SCIPAL_CORE_DSN 未配置的 import/paper 测试 + test_rag_control manifest count 4 != 3 预存差异），68 skipped
```

## 4. 风险与边界

- 本轮只生成迁移 SQL + lock + 单测；**未对任何真实 PostgreSQL 执行 migration**。
- `record_feedback` / `propose_skill` / `review_skill` 目前只在服务层可用；未暴露 HTTP 端点（新增端点需先修改 `ARCHITECTURE.json` 并获“批准修改”）。
- 记忆不会自动改 ToolContract / ToolRelease / 仲裁状态；skill 生效需人工审批且走新 ToolContract revision。
- 未引入 FluxMem / PEMS 依赖；docs / literature 仍分开检索。
- 净变更 > 300 行，按 LARGE 处理；不得自动合并，需人类 review + “批准合并”。

## 5. 未完成 / 下一步

```text
M3（P2）：离线巩固候选 playbook、领域回放指标、仲裁先例只读检索、ArbitrationFeedback cause 分类
是否增加 memory HTTP 端点：待人类确认（需先批准 ARCHITECTURE.json 修改）
是否在测试/本地 PG 执行 127 migration：待人类确认
```
