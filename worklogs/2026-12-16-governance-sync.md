# Worklog：治理文件同步检查（2026-12-16）

## 检查结果

- `ARCHITECTURE.json`：`validate_arch` 通过，json_routes=463 / app_routes=463；`api.routes` 数量一致。
- `codemap.md`、`docs/architecture/generated/code-map.*`、`import-map.*`、`route-flow.*`、`binding-map.*`、`routes.*`：`generate_all --check` 与各自 `--check` 全部 OK。
- `contract/spec.json`、`spec_exec`、`docs/sdd/CHECKLIST.generated.md`：`spec_compile --check`、`emit_checklist --check`、`check_spec_trace` OK。
- `deploy/migrations.lock.json`：`migration_status --check` → migrations=129 errors=0。
- `docs/architecture/boundary-map.json`：**发现陈旧例外**，删除 `mcp_server/code_server.py` 的 `mcp-direct-db-readonly` allowed 例外（code_server 已改为 code-rag HTTP，不再有直接 DB import）；`check_boundaries` 从 1 warning 变为 0 warnings。
- 同步修正：
  - `docs/architecture/SUBSYSTEM-BOUNDARIES.md` 当前结果从 1 warning 改为 0 warnings；
  - `docs/plans/subsystems/00-completion-plan.md` 基线；
  - `docs/architecture/module-map.md` 和 `docs/开发-模块手册.md` 的 web/MCP/plugins/DSH bundle 模块说明。
- 新增测试 `test_repo_boundary_map_has_no_stale_findings`，防止旧的 code_server 例外回流。

## 发现但未修改（需要批准/环境处理）

1. `ARCHITECTURE.json` 人类维护字段仍有过期内容：
   - `tech_stack.frontend` 仍是 `vanilla HTML/CSS/JS, PDF.js`（当前为 Vue 3 + TypeScript + Vite / web）；
   - `frontend_pages` 仍是旧 HTML 页面列表；
   - `deployment.compose` 仅列 `app/watch-cron/caddy/postgres`，实际 `docker-compose.yml` 还有 code-api、zoekt、paradedb、minio、pg-backup、lifecycle-cron 等。
   - 按规则 0.1，`ARCHITECTURE.json` 只读，未修改；需要人类“批准修改”后再改 JSON 并重新运行 validate_arch。
2. `scripts/check_data_boundary.py` 在本地 DSN 下失败：`core contains corpus tables: ['papers']`。这是本地数据库物理边界问题，不是生成物过期；未擅自删表。
3. `check_route_coverage.py --min 0.90` 退出 0，但列出 8 个未被覆盖端点；`capability_guard.py` 退出 0，有若干无 SDD reference 的 warning（预存）。
4. `check_boundaries --strict` 现在可通过（0 errors/0 warnings）。

## 验证

```text
generate_all --check: OK (6 artifacts)
validate_arch: json_routes=463 app_routes=463 OK
export_routes/codemap/code-map/code-graph/spec/checklist check: OK
boundary-map: 0 errors, 0 warnings
tests.test_check_boundaries: 3 tests OK
全量 unittest: 2426 tests; 0 failure + 8 errors (SCIPAL_CORE_DSN 未配置基线), 68 skipped
```


## 人类批准后的 ARCHITECTURE.json 修改

人类回复“批准修改”后，已同步：

- `generated_at`: 2026-12-10 -> 2026-12-16
- `tech_stack.frontend`: 旧 HTML/CSS/JS -> Vue 3 + TypeScript + Vite (web/), PDF.js
- `frontend_pages`: 旧 HTML 页面列表 -> 当前 Vue 路由列表
- `deployment.compose`: 实际 compose services 列表
- `deployment.volumes`: 实际 compose volumes 列表

随后重新运行 `generate_all --write`，`code-map` 生成物同步更新。
验证：`validate_arch` 463/463 OK；`generate_all --check` OK。
