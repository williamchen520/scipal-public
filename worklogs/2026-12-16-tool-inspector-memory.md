# Worklog: ToolInspector 巡检记忆（FluxMem 借鉴）

> 日期：2026-12-16
> 分支：`feat/fluxmem-inspector-memory`
> 状态：MERGED to `github/dev`（`030d41f2`，M1+M2；交接加固分支已合并到 `9a03c413`）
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
  - 经人类“批准修改”后新增 6 个 bio 端点（episodes 查询/feedback、skills 查询/提议/审批）
  - feedback 与 skill review 强制 require_human_action()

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
tests.test_tool_inspector + tests.test_tool_inspection_memory: 15 tests OK
test_bio*.py discover: 131 tests OK
test_arbitration*.py discover: 15 tests OK (2 skipped)
validate_arch: json_routes=463 app_routes=463 OK
migration_status --check: migrations=128 errors=0 OK
sql_guard 127_bio_tool_inspection_memory.sql: OK
check_insert_idempotency.py: OK
full unittest: 2395 tests; 1 failure + 8 errors（SCIPAL_CORE_DSN 未配置的 import/paper 测试 + test_rag_control manifest count 4 != 3 预存差异），68 skipped
```

## 4. 风险与边界

- 127 migration 已执行到本地测试库 `scipal_dev` 并验证（2 表 / 5 索引 / 授权）；**未**在 `scipal_core` 执行（当前可用角色无 CREATE 权限）。
- `record_feedback` / `propose_skill` / `review_skill` 已通过 6 个 HTTP 端点暴露；写操作强制 `require_human_action()`。
- 记忆不会自动改 ToolContract / ToolRelease / 仲裁状态；skill 生效需人工审批且走新 ToolContract revision。
- 未引入 FluxMem / PEMS 依赖；docs / literature 仍分开检索。
- 净变更 > 300 行，按 LARGE 处理；不得自动合并，需人类 review + “批准合并”。

## 5. 未完成 / 下一步

```text
M3（P2）：离线巩固候选 playbook、领域回放指标、仲裁先例只读检索、ArbitrationFeedback cause 分类
scipal_core migration：需要提供有 DDL 权限的 owner/superuser DSN
独立模型/人类冷启动演练：待执行（fresh worktree 机械验证已记录）
```
