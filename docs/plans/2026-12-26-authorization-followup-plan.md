# Authorization Follow-up Plan

来源：2026-12-26 授权改造复盘。A0-A8 已完成，但仍有执行面与可观测性缺口。

| ID | 优先级 | 工作项 | 范围 | 验收 |
|---|---|---|---|---|
| F1 | P0 | A6 principal 强制化 | TS Agent gateway / grant 在 auth-required 模式下缺少 principal 直接拒绝；补充 principal 传播与测试 | auth-required 缺 principal 拒绝；agent 正负向测试通过 |
| F2 | P0 | A5 审批绑定接入路由 | 将 `require_human_approval` 接入真正需要人工审批的高风险路由，保留 RBAC 分离 | 缺失/错误 actor/nonce/target 拒绝；allow/deny 测试通过 |
| F3 | P1 | A7 指标持久化与告警 | 进程内 policy_metrics 改为可导出/持久化，shadow 观察有明确窗口与告警 | 指标可查询；shadow 拒绝可观测/告警 |
| F4 | P1 | A3/A4 高风险 allow/deny 矩阵 | 为剩余高风险 route/object 端点补齐 allow + deny 测试矩阵 | 覆盖清单中每个高风险端点有负向测试 |
| F5 | P2 | A4 对象 ACL 推广 | projects / reviews / experiments / imports 等剩余域接入统一 object ACL | 跨 workspace 负向测试；list/detail 一致 |
| F6 | P2 | Legacy 语义收敛 | 评估移除 legacy action 名称与 ROLE_PERMISSIONS 兼容层 | 一条文档化策略路径；无重复授权逻辑 |

## 执行顺序

```text
F1 -> F2 -> F3 -> F4 -> F5 -> F6
```

每个阶段单独 PR，按当前流程等待人工批准后合并。

## 状态

```text
F1  DONE
F2  DONE
F3  DONE
F4  DONE
F5  DONE
F6  DONE
```
