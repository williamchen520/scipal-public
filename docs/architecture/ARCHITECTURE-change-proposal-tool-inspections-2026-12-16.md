# ARCHITECTURE.json 修改提案：ToolInspector 巡检记忆端点（2026-12-16）

> 状态：APPROVED by human “批准修改”（2026-12-16）— 已按提案修改 `ARCHITECTURE.json`（含 `api.groups` 与 `api.endpoints`）并恢复 6 个端点。
> 依据：`.dsh_rules` 0.1（ARCHITECTURE.json 只读）。
> 分支：`feat/fluxmem-inspector-memory`

## 1. 修改位置

`ARCHITECTURE.json` → `api.groups[17]`（name=`bio`）→ `routes` 数组。
在现有 `/api/bio/tool-contracts/inspect` 之后插入 5 条路径（覆盖 6 个 HTTP 端点）；同时补充 `api.endpoints` 的 6 条 rule 记录：

```json
[
  "/api/bio/tool-inspections/episodes",
  "/api/bio/tool-inspections/episodes/<episode_id>",
  "/api/bio/tool-inspections/episodes/<episode_id>/feedback",
  "/api/bio/tool-inspections/skills",
  "/api/bio/tool-inspections/skills/<skill_id>/<int:version>/review"
]
```

> 注：上面是 5 个路径字符串；实际新增端点为 6 个（GET/POST 复用同一路径）：
>
> ```text
> GET  /api/bio/tool-inspections/episodes
> GET  /api/bio/tool-inspections/episodes/<episode_id>
> POST /api/bio/tool-inspections/episodes/<episode_id>/feedback
> GET  /api/bio/tool-inspections/skills
> POST /api/bio/tool-inspections/skills
> POST /api/bio/tool-inspections/skills/<skill_id>/<int:version>/review
> ```

插入后的局部上下文：

```json
"/api/bio/tool-contracts/inspect",
"/api/bio/tool-inspections/episodes",
"/api/bio/tool-inspections/episodes/<episode_id>",
"/api/bio/tool-inspections/episodes/<episode_id>/feedback",
"/api/bio/tool-inspections/skills",
"/api/bio/tool-inspections/skills/<skill_id>/<int:version>/review",
"/api/bio/incidents",
```

## 2. 原因

M1/M2 已实现记忆存储与候选技能服务层（`services/runtime/tool_inspection_memory.py`），但为遵守 `ARCHITECTURE.json` 只读红线，本轮未暴露 HTTP 端点。用户已确认需要这些端点，用于：

1. 查询巡检 episode / 候选 skill；
2. 人工提交 episode feedback（accepted/rejected + failure_cause + evidence_refs）；
3. 提议候选 skill（candidate）；
4. 人工审批/拒绝候选 skill（`require_human_action()`）。

## 3. 影响面

| 面 | 影响 |
|---|---|
| 路由 | 新增 6 个 HTTP 端点（bio blueprint）；不修改既有路由行为 |
| 契约 | 不修改 `contract/spec.json`；不修改 `CONTRACT_FIELDS`；不修改 ToolContract 审批状态机 |
| 数据 | 使用已存在的 `bio_tool_inspection_episodes` / `bio_tool_inspection_skills`（127 migration；本地 `scipal_dev` 已执行） |
| 权限 | feedback 与 skill review 强制 `require_human_action()`；不改核心鉴权/tenancy 判定 |
| 生成物 | 需重新运行 `export_code_graph.py --write` / `generate_all.py`，使 route-flow/binding/import-map 与 ARCHITECTURE 同步 |
| 测试 | `tests/test_tool_inspection_memory.py` 恢复端点测试（列表、feedback 403/200、skill propose/review 403/200）；`validate_arch` 需 457→461 左右路由数通过 |

## 4. 待批准

已完成：

1. 修改 `ARCHITECTURE.json` 的 `api.groups[17].routes` 与 `api.endpoints`；
2. 在 `routes/bio.py` 增加上述 6 个端点；
3. 恢复端点测试（`tests/test_tool_inspection_memory.py`）；
4. 运行 `validate_arch.py`（json_routes=463 / app_routes=463 OK）与受影响测试；
5. 提交到 `feat/fluxmem-inspector-memory`（不自行 merge）。
