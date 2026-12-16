# Schema 影响报告：M3 仲裁 Feedback cause 分类（2026-12-16）

> 关联计划：[FluxMem 借鉴落地计划表](../plans/2026-12-16-fluxmem-inspector-arbitration-plan.md)（M3）
> 变更分级：Tier 2（schema / contract 变更）
> 状态：IMPLEMENTED on branch；`108_arbitration_feedback.sql` → `128_arbitration_feedback_cause.sql` 已按人类批准应用到本地 `scipal_core` 并验证
> 迁移：`deploy/sql/128_arbitration_feedback_cause.sql`
> 迁移锁：已登记，`migration_status.py --check` = `migrations=129 errors=0`

## 1. 改动

`arbitration.feedbacks` 新增可选字段 `cause`：

```sql
ALTER TABLE arbitration.feedbacks
    ADD COLUMN IF NOT EXISTS cause text NOT NULL DEFAULT ''
    CHECK (cause IN ('', 'evidence_missing', 'independence_violation',
                     'stale_evidence', 'policy_mismatch', 'other'));
```

- 默认 `''`，旧数据无需回填；应用层 `ArbitrationFeedback.cause` 默认 `""`，向后兼容。
- 允许值：
  - `evidence_missing`：证据缺失
  - `independence_violation`：独立性违反
  - `stale_evidence`：证据过期
  - `policy_mismatch`：policy 不匹配
  - `other`
- 不新增表、不改索引、不改授权（现有 `arbitration.feedbacks` 的 GRANT 覆盖新列）。

## 2. 代码影响

| 面 | 影响 |
|---|---|
| `services/arbitration/contracts.py` | `ArbitrationFeedback` 增加 `cause: str = ""` 与合法性校验；不改变状态机 |
| `services/arbitration/store.py` | `add_feedback` 写入/更新 `cause` 列；旧数据反序列化默认空字符串 |
| `services/arbitration/precedents.py` | 新增 M3.3 只读先例检索纯函数（advisory，不进入证据立场） |
| `services/arbitration/service.py` | 新增 `find_precedents`（只读；不改变 state、policy、decision） |
| `services/runtime/tool_inspection_memory.py` | 新增 `consolidate_candidates`（离线蒸馏候选 skill；仍需人工审批） |
| `services/runtime/inspection_memory_consolidation.py` | 新增 M3.1/M3.2 纯函数：候选检查蒸馏 + 领域回放指标 |
| 路由 / ARCHITECTURE.json | 不新增、不修改；本轮没有 HTTP 端点变更 |
| `contract/spec.json` | 不修改 |

## 3. 红线

- 不自动裁决、不自动迁移 case 状态、不改变 `distinct_agents` / `distinct_sources` / `human_required`。
- 先例检索只返回 advisory 结果，不写入 `supports`/`opposes` 证据或被裁决使用。
- 候选 skill 只写 `candidate`，仍需人类审批；不自动提升为 approved。
- 不引入 PEMS；M3.2 使用可复算的领域回放指标（critical-param recall/precision、gate false-positive、人工接受率、回归稳定性）。

## 4. 执行与回滚

```text
正向（需先有 DDL 权限的 owner/superuser DSN）：
  python scripts/apply_pg_migration.py \
    --sql deploy/sql/128_arbitration_feedback_cause.sql --pg-dsn <dsn> --apply

校验：
  python scripts/sql_guard.py deploy/sql/128_arbitration_feedback_cause.sql
  python scripts/migration_status.py --check
```

回滚（需人工确认；当前不自动执行）：

```sql
ALTER TABLE arbitration.feedbacks DROP COLUMN IF EXISTS cause;
```

## 5. M3 完成情况

- M3.1 离线巩固候选 playbook：已实现纯函数 `distill_candidate_skills` + store `consolidate_candidates`（candidate 状态，人工审批后生效）。
- M3.2 领域回放指标：已实现 `replay_metrics`（critical-param recall/precision、gate false-positive、人工接受率、回归稳定性）。
- M3.3 仲裁先例只读检索：已实现 `precedents.find_precedents` + `ArbitrationService.find_precedents`，仅 advisory。
- M3.4 feedback cause：已实现 contract/store/迁移 128。
- M3.5 回放评估与人类评审：**待真实历史 sample + 人类评审**，未伪造数据。

## 6. 本地验证

```text
tests.test_arbitration_contracts + test_arbitration_precedents + test_inspection_memory_consolidation + test_tool_inspection_memory: 21 tests OK
migration_status --check: migrations=129 errors=0 OK
```

执行记录（2026-12-16）：

- 本地 `scipal_core` 通过 PostgreSQL 容器超级用户 `scipal` 先执行 `108_arbitration_feedback.sql`（创建 `arbitration.feedbacks`、索引与授权），再执行 `128_arbitration_feedback_cause.sql`（新增 `cause` 列）；验证 `arbitration.feedbacks`、`cause` 默认 `''`、`scipal_core_app` INSERT / `scipal_core_reader` SELECT 均通过。
- `scipal_dev` 没有 `arbitration` schema，因此未对 `scipal_dev` 执行 108/128。
- 前置依赖关系：128 依赖 108；后续在别的环境执行时应按 `108 → 128` 顺序。
