# Worklog: DSH–SciPal 边界治理补强（P0）

> 日期：2026-12-16
> 分支：`fix/dsh-scipal-boundary-hardening`
> 计划：[计划](D:/sciPal/docs/plans/2026-12-16-dsh-boundary-hardening.md)
> 状态：P0 implemented，待人类评审；P1 pending

## 1. 背景

用户要求核实 SciPal 是否真正有 DSH/SciPal 边界治理。审计发现：

- 文档和部分门禁存在；
- `check_invariants.py` 的 I9 因扫描目录不对而 `skipped`；
- `hypothesis_action` 的人工动作与 `agent_tasks/decision` 缺少 human gate；
- MCP 工具面没有 allowlist，`bridge-contract.json` 只覆盖 smoke 子集。

## 2. 失败先行的测试（父提交上）

新增 `tests/test_dsh_boundary_governance.py`，在实现前运行：

```text
FAIL: test_agent_cannot_review_reopen_assess_or_promote (200 != 403)
FAIL: test_agent_cannot_decide_waiting_task (200 != 403)
FAIL: test_repo_i9_is_not_skipped ('skipped' != 'pass')
ERROR: test_mounted_servers_and_tools_match_policy (mcp-boundary.json missing)
```

## 3. 实现

- `routes/hypotheses.py`
  - 新增 `HUMAN_GATED_ACTIONS = {"assess","review","reopen","promote"}`
  - 这些 action 调用 `require_human_action()`
  - `require_human_action` 的 HTTPException 直接上抛（不被通用 except 吞掉）
  - agent + 正确 human header 可通过；`add_version` 等 proposal 动作保持可用
- `routes/agent_tasks.py`
  - `/decision` 增加 `require_human_action()`
- `scripts/check_invariants.py`
  - I9 扫描目录增加 `mcp_server`、`packages/dsh-scipal`
- `packages/dsh-scipal/mcp-boundary.json`
  - 10 个已挂载 server × 102 个工具的实际 allowlist
  - human-gated 清单：artifact_promote / artifact_set_scope / task_decide / hypothesis_action 的 assess/review/reopen/promote
- `packages/dsh-scipal/bridge-contract.json`
  - 每个 server 的 tools 与实际 `list_tools()` 完整对齐（此前只有 smoke 子集）
- `packages/dsh-scipal/package.json`
  - 将 `mcp-boundary.json` 纳入 bundle files
- `mcp_server` 工具描述补充 human-gate 说明
- `.github/workflows/executable-contract.yml`
  - invariant behavior tests 增加 `test_check_invariants` 与 `test_dsh_boundary_governance`

## 4. 验证

```text
tests.test_dsh_boundary_governance tests.test_check_invariants tests.test_hitl_invariants
  tests.test_hypothesis_ownership tests.test_human_action tests.test_scheduler_mcp
  tests.test_mcp_rag_tools tests.test_mcp_paper_upload: 35 tests OK

scripts/check_invariants.py:
  invariants: 11 pass=4 fail=0 manual=7 skipped=0
  I9: pass
```

## 5. 风险与未完成

- P1 凭证隔离未做：DSH 进程/本地 agent 仍可能读取 `.env`；MCP server 仍使用环境 DSN 启动；这不是操作系统层面的强隔离。
- `scipal-data` 的 `artifact_update` / `cloud_send` 等工具尚未逐个 human-gate 审核。
- `Harness-Boundary-and-MCP-Contract.md`、bundle README 等文档仍有状态/数量漂移。
- 需要人类明确“批准合并”后才能合并到 `github/dev`。


全量 unittest（无环境变量）：2425 tests；0 failure + 8 errors（SCIPAL_CORE_DSN 未配置基线），68 skipped。


## 6. P1 追加

### 凭证隔离（API-only MCP）
- 新增 `mcp_server/_env.py`：`load_api_env_file()` 只从 `SCIPAL_API_ENV_FILE` 读取 API base/token 等工作变量白名单，不读取 `SCIPAL_CORE_DSN`/`SCIPAL_CODE_DSN`。
- `artifact_server`、`hypothesis_server`、`paper_server`、`scheduler_server` 改用安全 loader。
- `code_server` 仍需 code/core DSN 做 code RAG 与 authz，暂保留为明确例外；OS/容器级隔离需部署侧后续执行。

### data artifact gate
- `plugins/data_sandbox/routes.py` 的 PUT artifact 更新增加 `require_human_action()`；
- `mcp-boundary.json` 的 human-gated 清单增加 `scipal-data/artifact_update`；
- `cloud_send` 保留为 `cloud_gate` 之后的编排写操作，并在审计中记录。

### DSH 版本门禁
- `dsh_bridge_smoke.py` 检测安装的 DSH 版本，版本不匹配默认失败（`--skip-version-check` 提供显式例外）；
- 本机安装版本 `24.22.3`，strict smoke PASS；
- `bridge-contract.json` 与 `docs/ops/DSH-version-lock.md` 更新为 `24.22.3` / `stable`。

### 文档校准
- 更新 `SUBSYSTEM-BOUNDARIES.md`、`Harness-Boundary-and-MCP-Contract.md` 状态头；
- 更新 bundle README 的 10 server / 102 tools 说明，并指向 `mcp-boundary.json`；
- 补 `tests.test_dsh_boundary_governance` 的环境隔离、data gate、版本解析测试。

### 验证
```text
相关测试：39 tests OK
dsh_bridge_smoke（strict）：PASS
全量 unittest：2425 tests；0 failure + 8 errors（SCIPAL_CORE_DSN 未配置基线），68 skipped
```


## 7. P1 追加：拒绝调用审计与版本一致性

- `require_human_action()` 增加 best-effort 审计：`_audit_denial()` 写 `public.audit_events`，`aggregate_type=security`、`action=human_action_denied`、`result=denied`，记录 actor/workspace/path/reason；审计写失败不改变拒绝结果。
- `HumanActionTests` 增加拒绝审计测试。
- `mcp-boundary.json` 增加 `dsn_exceptions`，显式记录 `scipal-code` 的 code/core DSN 例外。
- 增加 `test_version_lock_doc_matches_contract`，防止 `DSH-version-lock.md` 与 `bridge-contract.json` 版本漂移。
- 相关测试增加 3 个（拒绝审计 1、策略/版本文档 2）。


## 8. P1 追加：code_server 改为 HTTP code API

- `mcp_server/code_server.py` 不再 import `code_rag`/`psycopg`，不读取 code/core DSN；
- `code_search` / `code_status` / `code_context` / `code_trace` 通过 `SCIPAL_CODE_API_URL`（默认 `http://127.0.0.1:5010`）转发到独立 code-rag HTTP 服务；
- 发送 `X-SCIPAL-Internal-Token` 与 `X-SCIPAL-Workspace-Id`；缺少内部 token 明确报错；
- `SCIPAL_API_ENV_FILE` 安全 loader 增加 `SCIPAL_CODE_API_URL`；
- `packages/dsh-scipal/cordis.patch.yml` 移除 code/paper 的 `SCIPAL_CODE_ENV_FILE`；
- `mcp-boundary.json` 的 `dsn_exceptions` 清空；
- 新增测试：code search/status 走 HTTP、缺少 token 失败、code_server 无 DB/`code_rag` import。

验证（本批）：
```text
tests.test_mcp_rag_tools + tests.test_dsh_boundary_governance: 19 tests OK
```


## 9. P1 追加：系统综述人工决策 gate

- `routes/systematic_review.py` 的 `POST /<project>/screen` 与 `POST /<project>/adjudicate` 增加 `require_human_action()`；
- `mcp-boundary.json` 的 human-gated 清单增加 `scipal-search/review_screen` 与 `scipal-search/review_adjudicate`；
- `scipal-search` MCP 工具描述标记 human-gated；
- 新增测试：agent 无 human header 时不能 screen/adjudicate；用户 principal 可以 screen；
- 保留的开放写工具：`cloud_send`（cloud_gate 后的编排写）、`review_evidence` / `review_import_records` / `review_extract_pico` 等自动化提取/导入动作（后续继续审查）。


## 10. P1 收尾：写工具清单与安装版本门禁

- `mcp-boundary.json` 新增 `allowed_write_tools`：显式列出允许 DSH 执行的编排写工具（下载/任务/导入/证据提取/PICO/cloud_send/rag_plan 等）；
- 测试保证 allowed_write_tools 均在 allowed_tools 中，且不与 human_gated 工具重叠；
- `scripts/precheck_dsh_bundle.py` 新增 `check_dsh_version()`：bundle 安装前检查实际 DSH 版本与 bridge-contract 一致，不一致视为校验失败；
- `docs/ops/DSH-version-lock.md` 升级流程加入 precheck 步骤；
- 新增测试：precheck 正确版本通过、错误版本失败。

验证：
```text
tests.test_dsh_boundary_governance + tests.test_check_plugins: 19 tests OK
```


## 11. P1 追加：DSH 凭证暴露静态门禁

- 新增 `scripts/check_dsh_secret_exposure.py`：
  - 扫描 `cordis.patch.yml` 的直接 secret-like env key（DSN/PASSWORD/SECRET/HUMAN_ACTION/API_TOKEN/INTERNAL_TOKEN）；
  - 扫描 bridge contract 中所有已挂载 MCP 脚本，禁止 `psycopg`、`code_rag` import、`SCIPAL_CORE_DSN`、`SCIPAL_CODE_DSN`、`SCIPAL_PG_DSN`；
- 接入 `.github/workflows/pr.yml` 的 DSH secret exposure guard（code change 时运行）；
- 新增 `docs/ops/DSH-Credential-Isolation.md`，说明仓库级已实现控制与仍需部署侧执行的 OS/容器隔离；
- 新增测试 `test_mounted_mcp_surface_has_no_direct_secret_exposure`。

验证：
```text
scripts/check_dsh_secret_exposure.py: OK
相关测试通过
```


## 12. P1 追加：完整 DSH smoke 接入 self-hosted CI

- `.github/workflows/eval.yml` 新增 `DSH bridge smoke (strict version gate)` 步骤；
- 该 workflow 在 self-hosted Windows runner 上运行（与 Flask :5000 同环境），覆盖完整 10-server bridge smoke；
- Ubuntu CI 仍只运行版本解析/契约单测，不启动 DSH GUI；
- 更新 `docs/ops/DSH-version-lock.md` 说明。
