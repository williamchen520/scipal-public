# DSH–SciPal 边界治理补强计划

> 日期：2026-12-16
> 分支：`fix/dsh-scipal-boundary-hardening`
> 状态：P0 IMPLEMENTED（待人类评审）；P1 PENDING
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

## 3. P1 待办（本轮未做）

1. **凭证隔离**：确保 DSH 进程不持有 DB DSN；MCP server 只拿 API token；验证 `.env` 不可被 DSH 直接读取；必要时独立系统用户/容器。
2. **MCP 工具分级**：对 `scipal-data`（`artifact_update`、`cloud_send` 等）与其他写工具做 human-gate 审核并补策略。
3. **文档一致性**：统一 `Harness-Boundary` 的状态标注、`SUBSYSTEM-BOUNDARIES` 的 machine-check 状态、bundle README 的 server 数量与工具数。
4. **DSH 版本门禁**：让 `dsh_bridge_smoke.py` 校验实际安装版本并接入 CI/发布流程。
5. **运行时审计**：确认 DSH/MCP 调用的 actor、workspace、source 在审计链中可区分；对拒绝调用记录审计事件。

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
