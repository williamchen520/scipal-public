# Code Capability Retrospective — 2026-12-20

## 基线

```text
dev:        1c85ca42
tests:      2753 passed / 70 skipped
migrations: 145
routes:     469 route+method
code size:  135390 lines
budget:     warning 150000 / limit 175000
pending:    no open PR at the time of this retrospective
```

## 状态说明

```text
[x] 已完成
[ ] 待执行
[-] 暂不执行
```

## 复盘表

| 编号 | 缺口 / 优化项 | 当前状态 | 影响 | 建议动作 | 优先级 | 执行决定 | 验收标准 |
|---|---|---|---|---|---|---|---|
| R-01 | 外部信任根达到生产级（KMS / HSM / 非对称签名 / key id） | 当前为 env 或文件 HMAC key | 无法提供硬件级或外部密钥托管和不可抵赖签名 | 保留现有 HMAC provider；在有外部设备或 KMS 后增加 provider 接口与 key id | P0 | [-] 暂不执行：当前没有外部设备 | 外部 KMS/HSM 签名及验证链路验证通过 |
| R-02 | GitHub Actions 不可用 | 本地 CI 入口已补；GitHub Actions 仍受 billing 阻断 | 合并门禁仍依赖本地证据与人工批准 | 恢复 GitHub billing；本地运行 `python scripts/local_ci.py` | P0 | [ ] 本地入口已补；远端待 billing 恢复 | 远端 CI 能启动并覆盖测试、架构、迁移、预算检查 |
| R-03 | PostgreSQL E2E 没有固定环境 | 本地 PG16 E2E runner 已补；默认套件仍为 70 skipped | 集成分支默认套件覆盖不足，需要单独跑 runner | 运行 `python scripts/local_pg_e2e.py` | P0 | [x] 已完成 | 一条命令可启动临时 PG16 并跑通代码能力/ memory/审批 E2E |
| R-04 | approval 到期没有后台扫描 | approval expiry sweeper 与 CLI 已补；到期状态可主动持久化 | 需部署调度器定时运行 sweeper | 运行 `python scripts/sweep_approvals.py` | P0 | [x] 已完成 | 超过 expires_at 的 active approval 被 sweeper 转为 expired 并写审计事件 |
| R-05 | ActionUnit 没有独立表和生命周期 | 已实现 `action_units(contract)` adapter；已作出长期复用 workflow contract 的决策 | 独立 ActionUnit 生命周期仍需多 Agent 编排需求触发 | 保留 adapter 作为投影；需要独立生命周期时再引入表 | P1 | [x] 已完成（决策：复用 workflow contract） | 有独立 ActionUnit 存储/版本模型或明确决定长期复用 workflow contract |
| R-06 | 审计报告 UI 缺少筛选、分页、导出 | 审计报告 UI 已支持状态筛选、分页与 CSV/JSON 导出 | 仍受后端 limit=50 约束 | 继续按现有格式扩展 | P1 | [x] 已完成 | 可按 approval/run/memory 状态筛选、分页并可导出 |
| R-07 | 前端缺少回归测试 | Playwright 已覆盖审计页、Code Workbench 与 Viewer | 浏览器测试需 Node/Playwright 环境 | 运行 `cd frontend/e2e && npm ci && npx playwright test` | P1 | [x] 已完成 | 审计页/工作台核心渲染有自动化回归用例 |
| R-08 | memory hints 仍以展示为主 | hints 支持 outcome 过滤与 created_at/outcome 排序；过期 memory sweeper 已补 | hints 仍不建议自动覆盖生成参数 | 运行 `python scripts/sweep_parameter_memory.py`；行为边界写入文档 | P1 | [x] 已完成 | memory hints 可过滤/排序，过期记录可批量清理，行为边界有文档 |
| R-09 | `planned_json::jsonb` 查询需要性能验证 | recent runs 使用 MATERIALIZED CTE 先 LIMIT 再 cast；新增 report 索引 migration | 实际生产大数据量基准仍建议在部署后复测 | 迁移 `145_audit_report_indexes` 并观察报告延迟 | P2 | [x] 已完成（索引/CTE；部署后基准复测） | 大数据量基准下审计报告延迟在目标范围内 |
| R-10 | 文档计数容易漂移 | `scripts/check_scale_counters.py` 已接入 local CI 与 PR workflow | test count 依赖 run_tests 汇总文件 | 修改计数后运行 `python scripts/check_scale_counters.py` | P2 | [x] 已完成 | CI/本地检查能发现 README/codemap 计数不一致 |
| R-11 | 治理例外文件依赖手工维护 | `scripts/check_governance_exceptions.py` 校验格式、唯一性与 PR 顺序 | Follow-up 内容仍需人工填写 | 本地 CI 与 PR workflow 自动执行 | P2 | [x] 已完成 | 重复、乱序或缺失 PR 的治理记录能被自动发现 |
| R-12 | 代码预算余量有限 | 135,697 / warning 150,000；ADR 已同步基线与门禁 | 后续仍可能继续增长 | 保持 `code_budget --strict` 门禁；新增功能优先插件化，小步提交 | P2 | [x] 已完成 | 后续改动保持在 warning 前并与行为变更同步测试 |

## 建议执行顺序

```text
1. R-02 恢复 CI
2. R-03 固定 PG16 E2E 环境
3. R-04 approval expiry sweeper
4. R-06 + R-07 审计报告筛选/分页/导出与前端回归
5. R-08 memory hints 过滤与过期清理
6. R-05 ActionUnit 独立模型（先确认多 Agent 编排需求）
7. R-09 / R-10 / R-11 / R-12 性能和质量自动化
```

## 已闭环能力（截至本次复盘）

```text
Audit Chain v2
  事件版本、hash chain、覆盖 profile、审计 UI

Human approval
  issued / used / expired / revoked / denied
  scope / workspace / target digest / trust-root
  撤销路由、撤销原因、effective_state

Code capability
  proposal / candidate / attestation / freeze / tool release / gate
  parameter / code / environment / evidence digest
  确定性参数提取 + docs / PDF / LLM inferred

Parameter memory
  record / query / hints / invalidate / expire
  BioRun completion 写入
  PostgreSQL E2E
  审计报告和 BioRun hints UI

ActionUnit / checkpoint / gate
  contract-hash 版本 ActionUnit adapter
  checkpoint / branch / human gate 审计事件
```

## 本次执行例外

```text
R-01（外部信任根生产级）暂不执行。
原因：当前没有外部设备 / KMS / HSM，继续使用 env 或密钥文件 HMAC trust-root。
其余条目按优先级待执行。
```
