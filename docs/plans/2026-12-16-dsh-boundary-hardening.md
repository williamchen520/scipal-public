# DSH–SciPal 边界治理补强计划

> 日期：2026-12-16
> 分支：`fix/dsh-scipal-boundary-hardening`
> 状态：P0 IMPLEMENTED；P1 PARTIAL（code-level：env 白名单、data/systematic review gates、写工具清单、版本门禁、拒绝审计、文档已完成；OS/容器级隔离与 CI 全量 smoke 仍待部署侧处理）
> 依据：[Subsystem Boundaries](../architecture/SUBSYSTEM-BOUNDARIES.md)、[Harness 边界与 MCP 契约](../architecture/Harness-Boundary-and-MCP-Contract.md)、[HITL Architecture v1](../architecture/HITL-Architecture-v1.md)

## 1. 审计结论

现有边界治理是“架构规则 + 部分代码门禁 + 部分测试”，不是全链路机器强制。审计发现：

1. `hypothesis_action` 的 `review/reopen/assess/promote` 路由没有 `require_human_action()`；DSH 以 `kind=agent` 调用时可能执行人工评审/提升。
2. `agent_tasks` 的 `/decision` 路由没有 `require_human_action()`；DSH 可能自行决定 waiting task。
3. `scripts/check_invariants.py` 的 I9 只扫描 `dsh/`、`orchestration/`、`services/orchestration/`，实际 MCP 代码在 `mcp_server/`，导致 I9 `skipped`。
4. MCP 暴露面没有 allowlist：`bridge-contract.json` 只列 smoke 所需的子集，无法阻止新增危险工具。
5. `check_invariants` 未接入 CI；`dsh_bridge_smoke` 只检查工具存在，不校验实际 DSH 版本。

## 2. P0 任务

| 任务 | 状态 | 说明 |
|---|---|---|
| P0-1 hypothesis 人工动作加 gate | DONE | `review` / `reopen` / `assess` / `promote` 需要 human action；agent 无 header 返回 403；`add_version` 等 proposal 动作仍可用 |
| P0-2 agent task decision 加 gate | DONE | `/api/agent-tasks/<id>/decision` 需要 human action |
| P0-3 I9 扫描路径修复 | DONE | `mcp_server/` 与 `packages/dsh-scipal/` 纳入 I9；真实仓库 I9 从 skipped 变为 pass |
| P0-4 MCP surface allowlist | DONE | 新增 `packages/dsh-scipal/mcp-boundary.json`；bridge-contract 与实际 `list_tools()` 对齐；测试禁止未审批的新工具 |
| P0-5 CI 接线 | DONE | `executable-contract.yml` 的 invariant behavior tests 增加 `test_check_invariants` 与 `test_dsh_boundary_governance` |

## 3. P1 状态

1. **凭证隔离 — PARTIAL**：`mcp_server/_env.py` 只为 API-only MCP server 读取 `SCIPAL_API_BASE/TOKEN` 等白名单变量，不再把部署 `.env` 的 `SCIPAL_CORE_DSN`/`SCIPAL_CODE_DSN` 复制进 artifact/hypothesis/paper/scheduler/code 进程。`code_server` 已改为通过 `SCIPAL_CODE_API_URL`（默认 5010）调用 code-rag HTTP API，不再 import `code_rag`/`psycopg`；`mcp-boundary.json` 的 `dsn_exceptions` 已清空。code_rag 服务自身与 OS/容器级隔离仍需部署侧处理。
2. **MCP 工具分级 — DONE（policy inventory）**：`artifact_promote` / `artifact_set_scope` / `task_decide` / `hypothesis_action` 的评估、评审、重开、提升、data `artifact_update`、systematic review `review_screen` / `review_adjudicate` 均 human-gated；`cloud_send`、自动证据提取、PICO 抽取、导入、任务创建等作为 AI 编排写工具显式列入 `allowed_write_tools`。
3. **文档一致性 — PARTIAL**：已更新 `SUBSYSTEM-BOUNDARIES.md`、`Harness-Boundary-and-MCP-Contract.md` 状态头、bundle README 的 server/tool 数量，并让 bridge-contract 与实际工具面对齐。
4. **DSH 版本门禁 — DONE（安装/烟测路径）**：`dsh_bridge_smoke.py` 与 `precheck_dsh_bundle.py` 均校验安装版本；本机 `24.22.3` 验证通过后 contract/lock 更新为 `24.22.3`（stable）。CI 目前运行的是版本解析/契约单测，不在 GitHub Ubuntu runner 上启动 DSH GUI。
5. **运行时审计 — DONE（best-effort）**：`require_human_action()` 对被拒绝的调用写 `security/human_action_denied` 审计事件（含 actor/workspace/path/reason；写审计失败不改变拒绝结果，只记录 warning）。MCP 传输层拒绝事件的统一审计仍需后续验证。

## 4. 验证命令与证据

```text
tests.test_dsh_boundary_governance tests.test_check_invariants tests.test_hitl_invariants
  tests.test_hypothesis_ownership tests.test_human_action tests.test_scheduler_mcp
  tests.test_mcp_rag_tools tests.test_mcp_paper_upload: 35 tests OK

scripts/check_invariants.py:
  invariants: 11 pass=4 fail=0 manual=7 skipped=0
  I9: pass

npm run build / npm test / npm run test:e2e 不涉及本轮（无前端改动）
```

本轮不改变 ARCHITECTURE.json、schema 或 migration；只加强路由授权、MCP 工具面策略、静态不变量与 CI。
