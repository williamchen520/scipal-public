# FluxMem 借鉴落地计划表（2026-12-16）

> 地点：SciPal 巡检器（ToolInspector）与仲裁系统（Arbitration）
> 状态：M0/M1/M2 DONE（已合并 github/dev，2026-12-16）；M3 IN PROGRESS（M3.1–M3.4 已在分支实现，M3.5 待评审）
> 分支：`feat/fluxmem-inspector-memory`
> 变更分级：M0 Tier 0；M1 Tier 1；M2 预计 Tier 2（涉及持久化/schema）；M3 Tier 2 / LARGE（涉及离线巩固与先例检索）
> 主题：只借 FluxMem 的「三层记忆 + 三阶段演化」骨架；不引入 FluxMem 依赖，不改变人审与裁决权分离。

## 0. 目标与非目标

**目标**

1. 让 ToolInspector 的巡检结果从一次性的 draft，变成可追溯、可复用的「证据 + 巡检轨迹 + 候选程序性知识」。
2. 用失败反馈（人工拒绝、validation 失败、incident）驱动巡检规则的候选修复，而不是让模型静默改契约。
3. 让 Arbitration 从已结案例中检索先例、归因失败原因、沉淀候选 playbook；裁决仍由确定性状态机和人类完成。

**非目标（红线）**

- 不引入 `FluxMem` / `PEMS` 作为运行时依赖或验收指标；改用可回放的领域指标。
- 不让记忆自动修改 approved ToolContract、证据关系、claim 状态或仲裁结论。
- 不把 docs 与 literature 的检索分数合并成一个总分（保留现有分离原则）。
- 不让历史 case/先例成为 `supports` / `opposes` 证据，避免自证循环。
- 不修改 `ARCHITECTURE.json`；M1 不碰 schema / migration / contract。
- 不处理 ShareLab 的 CVPR 视频 FluxMem（视觉 token 压缩，与本主题无关）。

## 1. FluxMem → SciPal 映射原则

| FluxMem | SciPal 对应物 | 计划落点 | 约束 |
|---|---|---|---|
| SemanticNode（事实知识） | tool_docs / literature evidence | 参数级证据引用；两库分开 | 只关联，不合并分数 |
| EpisodicNode（执行轨迹） | 目前无持久化巡检轨迹；仲裁 case 已有 case/position/decision/events | P0 输出 episode；M2 落库；仲裁先例作为 episode | 必须带 tool_id/version/code_digest/时间/结果 |
| ProceduralNode（可复用技能） | ToolContract / 巡检规则 / 仲裁 playbook | M2 候选 skill；人工审批后才生效 | 版本化、evidence_refs、可回滚 |
| GroundEdge（事实→步骤） | 参数抽取结果 → docs/lit 证据 | P0 在 draft 中显式建立引用 | 不改变现有抽取器语义 |
| DistillEdge（轨迹→技能） | incident/validation → known_issues/failure_modes/recommended_checks | M2 离线或触发式蒸馏候选 | 不得自动改 approved contract |
| StepLinkEdge（临时步骤连接） | 单次巡检/仲裁内的临时关联 | P0 `inspection.memory` 子图骨架 | 不落库，仅结构化输出 |
| Stage I 初始连接 | ToolInspector 按参数逐个 resolve | P0 汇总为一次巡检的 memory 块 | 保持 docs/lit 分开 |
| Stage II 反馈修正 | ArbitrationFeedback 已能路由到 agent（参数级、human gate） | M2 增加失败归因分类，生成候选修复 | 轮次上限 + human gate |
| Stage III 巩固 + PEMS | 无 | M3 离线聚类 + 回放评估 | 用领域指标替代 PEMS；先离线 |
| Typed edge / 依赖失效 | 设计稿 §7.3 已有重新巡查触发条件 | M2 显式依赖 hash + stale 标记 | stale 只触发复核，不自动改契约 |

## 2. 里程碑总表

| ID | 里程碑 | 主题 | 状态 | 变更分级 | 门禁 / 验收 |
|---|---|---|---|---|---|
| M0 | 计划冻结 | 本计划 + JSON；确认边界与优先级 | DONE | Tier 0 | plan md+json 存在；用户确认后进入 M1 |
| M1 | P0：巡检输出与记忆骨架（无 schema） | 四个空字段接上来源；draft 增加 `inspection.memory`（semantic/episodic/procedural 骨架）；不落库 | DONE（已合并） | Tier 1 | 受影响单测通过；`test_tool_inspector.py` 全过；路由仍返回 `inspection_draft_requires_human_review`；无 schema/contract 改动 |
| M2 | P1：失败归因 + 候选 skill + stale 触发 | 持久化巡检 episode；人工拒绝/validation/incident 归因；候选 skill 审批；依赖 hash 失效 | DONE（已合并） | Tier 2（schema/持久化） | 人类评审 + 影响面报告 + 全量测试；不自动改 approved contract |
| M3 | P2：离线巩固 + 仲裁先例 + feedback cause | 离线聚类蒸馏候选 playbook；仲裁先例只读检索；ArbitrationFeedback 增加 cause 分类 | IN PROGRESS | Tier 2 / LARGE | 回放评估；人工评审；>300 行按 LARGE 流程 |

## 3. M1 / P0 详细任务表（待第一个执行）

| ID | 任务 | 文件 | 状态 | 验收 |
|---|---|---|---|---|
| M1.1 | 定义 `inspection.memory` 输出骨架：`semantic`（参数→docs/lit 证据引用，分开）、`episodic`（本次巡检摘要 + episode_id）、`procedural`（空数组，预留 candidate 形态） | `services/runtime/tool_inspector.py` | DONE | 字段存在且结构稳定；episode_id 由 tool_id/version/code_digest/sources 决定，确定性可复算 |
| M1.2 | 把 `known_issues` 接到可追溯来源：冲突参数生成 candidate issue（含 provenance） | 同上 | DONE | 冲突被记录为 candidate，带 parameter / values / sources；不自动消解冲突 |
| M1.3 | 把 `failure_modes` / `recommended_checks` 接到确定性巡检发现：critical 但无证据 → failure_mode `unsupported_critical_parameter`；仅有 literature 证据 → 建议核对官方文档；冲突 → 建议人工裁决 | 同上 | DONE | 非空、带 provenance（source_kind/ref/evidence_id）；状态均为 candidate |
| M1.4 | 支持 payload 可选传入 `known_issues` / `failure_modes` / `recommended_checks` / `validation_refs`（向后兼容），规范化并标记来源；`validation_refs` 不凭空生成 | 同上 | DONE | 传入值被保留并带来源；未传入时 `validation_refs` 仍为 `[]` |
| M1.5 | 增加单测覆盖：冲突→known_issues/recommended_checks、无证据 critical→failure_modes、payload 透传、docs/lit 仍分离、现有路由状态不变 | `tests/test_tool_inspector.py` | DONE | `python -m unittest tests.test_tool_inspector -v` 通过；现有 4 个测试不弱化 |

## 4. M2 / P1 详细任务表（需 human review + schema 批准）

| ID | 任务 | 说明 | 状态 | 验收 |
|---|---|---|---|---|
| M2.1 | 巡检 episode 持久化设计 | 新增/复用 store 保存 inspection episode 与 evidence 引用；先出 schema 影响面报告，人类评审后再迁移 | DONE（已合并） | Tier 2 影响报告 + 人类评审；不破坏现有 ToolContract/Arbitration 表 |
| M2.2 | 失败归因分类 | 人工拒绝 draft / validation 失败 / incident 触发：`extraction_miss`、`doc_conflict`、`criticality_misjudged`、`version_drift`、`evidence_missing`、`validation_failure`、`incident_recurrence` | DONE | 归因可追溯；每类有 evidence_refs；LLM 只能提议，人审通过才落候选 skill |
| M2.3 | 候选 skill 版本化 | `candidate → approved/rejected`；字段：skill_id、scope、rule、source_episodes、evidence_refs、version | DONE | 未经 human approve 不生效；生效必须走新 ToolContract revision（设计稿 §10.5.8） |
| M2.4 | 依赖 hash 与 stale 触发 | draft/contract 显式依赖 code_digest、tool_version、doc_version；任一变化标 stale，触发重新巡查 | DONE | 对齐设计稿 §7.3 触发条件；stale 只标记，不自动改内容 |
| M2.5 | 测试与回归 | 新增归因/skill/stale 单测；受影响模块 + 全量 unittest | DONE | 人类评审通过；全量测试绿 |

## 5. M3 / P2 详细任务表（离线巩固 + 仲裁）

| ID | 任务 | 说明 | 状态 | 验收 |
|---|---|---|---|---|
| M3.1 | 离线巩固候选 playbook | 聚类相似巡检 episode，蒸馏候选检查项/规则；人工审批后生效 | DONE（待评审） | 候选均带 source_episodes 与 evidence_refs；可回滚 |
| M3.2 | 领域回放指标替代 PEMS | 历史 sample 上评估：critical-param recall、误判率、人工采纳率、回归稳定性 | DONE（纯函数 + 测试） | 指标可复算、可对比；不以 PEMS 作为门禁 |
| M3.3 | 仲裁先例检索（只读） | 已结案 case → 相似 case 检索；只给人工仲裁者参考，输出审计事件 | DONE（只读纯函数 + service + audit event） | 先例不进入 supports/opposes 证据；`distinct_agents` / `distinct_sources` / `human_required` 不变 |
| M3.4 | ArbitrationFeedback 增加 cause 分类 | 可选字段 `cause`（证据缺失/独立性违反/证据过期/policy 不匹配），向后兼容 | DONE（迁移 128 未应用） | 旧数据可反序列化；不自动裁决；human gate 保留 |
| M3.5 | 回放评估与人类评审 | 先例检索/playbook 质量回放；必要时 LARGE 流程 + Worklog | PENDING | 人类评审通过；证据与风险写入 PR |

## 6. 治理与红线（每个里程碑都要检查）

```text
1. 一个 PR 一个主题；M1/M2/M3 分开，不混重构。
2. 记忆条目必须带来源：source_kind / ref / evidence_id / tool_id / tool_version / code_digest。
3. 记忆只能候选/建议，不可自动变成 approved contract、仲裁结论或 supports/opposes 证据。
4. 所有 memory 使用写审计事件；不展示未经处理的 stack trace。
5. 不合并 docs/literature 分数；不存原始患者数据，只存引用与元数据。
6. M1 无 schema；M2/M3 若动 schema/contract，先影响面报告 + 人类评审。
7. 不修改 ARCHITECTURE.json；不自行 merge（需人类批准）。
```

## 7. 测试与证据（M1 执行时）

| 检查 | 命令 / 依据 |
|---|---|
| 受影响单测 | `python -m unittest tests.test_tool_inspector -v` |
| 路由回归 | `tests/test_tool_inspector.py` 中 `ToolInspectorRouteTest` |
| 契约兼容 | 不修改 `CONTRACT_FIELDS`；`validate_contract` 仍接受四个列表字段 |
| 变更规模 | 统计净变更；M1 预期 < 300 行；超过则按 LARGE 停下 |
| 人工确认 | 开始 M1 前确认「P0 范围」与「是否需要分支 / PR」 |

## 8. 风险与未决问题

实现落地证据（2026-12-16）：

```text
branch: feat/fluxmem-inspector-memory
files:
  services/runtime/tool_inspector.py
  services/runtime/tool_inspection_memory.py
  routes/bio.py
  deploy/sql/127_bio_tool_inspection_memory.sql
  deploy/migrations.lock.json
  tests/test_tool_inspector.py
  tests/test_tool_inspection_memory.py
  docs/architecture/schema-impact-tool-inspection-memory-2026-12-16.md

tests:
  tests.test_tool_inspector + tests.test_tool_inspection_memory: 11 tests OK
  test_bio*.py discover: 131 tests OK
  test_arbitration*.py discover: 15 tests OK (2 skipped)
  validate_arch: json_routes=463 app_routes=463 OK
  migration_status --check: migrations=128 errors=0 OK
  sql_guard 127_bio_tool_inspection_memory.sql: OK
  full unittest: 2425 tests; 0 failure + 8 errors（SCIPAL_CORE_DSN 未配置），68 skipped
  check_insert_idempotency: OK; codemap regenerated; VERSION=V33.97
  local PG migration applied: scipal_dev（127_bio_tool_inspection_memory.sql；2 tables / 5 indexes / grants OK）
```

注意：M1 起初按“不新增路由”推进；随后按人类“批准修改”更新 `ARCHITECTURE.json`（`api.groups` + `api.endpoints`），
已在 `routes/bio.py` 暴露 6 个端点（episodes 列表/详情、feedback、skills 列表/提议/审批，写操作强制 `require_human_action()`）。
127 migration 已在本地测试库 `scipal_dev` 与本地应用库 `scipal_core` 执行并验证（`scipal_core` 通过容器超级用户 `scipal`；应用 DSN 无 CREATE 权限）。

| 风险 | 缓解 |
|---|---|
| 记忆变成“无来源的权威” | 强制 provenance；审计；human gate |
| 候选 skill 自动污染 approved contract | 只走新 revision + 人工审批；可回滚 |
| docs/lit 分数被混用 | 代码测试锁定分开输出 |
| PEMS 不透明、领域不适配 | M3 用回放领域指标替代 |
| 引入研究型依赖增加复杂度 | 不引入 FluxMem 包；在 SciPal 现有 store 上轻量实现 |
| 先例检索造成仲裁偏见 | 只读、仅人工参考、不进入证据立场 |

**当前已解决（2026-12-16）**

1. Tier 2 schema 设计已获人类批准，M1+M2 已合并到 `github/dev`。
2. `127_bio_tool_inspection_memory.sql` 已在本地测试库 `scipal_dev` 执行并验证。
3. HTTP 端点已按“批准修改”加入 `ARCHITECTURE.json` 并实现。

**仍待处理**

- M3.1–M3.4 已实现（分支 `feat/fluxmem-m3`）；M3.5 待真实历史 sample（当前还没有 sample）。
- 108 → 128 migration 已按人类批准应用到本地 `scipal_core` 并验证。
- 127 migration 已在 `scipal_core` 执行并验证（2026-12-16）；无需再执行。
- 本地旧 `dev` 分支与 `github/dev` 分叉（`f35a2791`），后续从 `github/dev` 切分支。
