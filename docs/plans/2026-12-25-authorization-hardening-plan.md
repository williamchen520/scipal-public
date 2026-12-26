# 2026-12-25 授权体系完善计划

## 1. 判断

当前系统并不是“没有授权”，而是授权能力分散在认证、角色、capability、
workspace 检查、人工批准和领域门禁中，缺少统一的策略决策层。

本计划的目标是建立：

```text
统一 Principal
  -> 统一策略判断
  -> 路由层 / service 层双重执行
  -> 对象级资源边界
  -> 可审计的 allow / deny 结果
```

需要明确区分：

```text
认证 Authentication    你是谁
授权 Authorization     你能对什么资源做什么动作
批准 Approval          这一次动作是否得到人工同意
```

当前 `require_human_action()` 属于批准门，不应替代授权判断。

---

## 2. 当前基线与缺口

当前仓库状态：

```text
production_lines     121512
modules              682
import cycles        0
parse_errors         0
capabilities         19
falsify 可解析        19 / 19
sdd 为空             0
tests                2892 (skipped=0)
```

现有授权相关能力：

```text
Principal / session / API token / desktop token / internal token
legacy authorize(user, workspace, action)
capability can(principal, capability, scope)
require_capability(principal, capability, scope)
require_human_action()
domain approvals: ToolContract, ToolRelease, publication/release, Bio gates, RAG review/finalize
workspace / owner / tenant / library scoping
```

当前主要缺口：

```text
1. legacy authorize 与 capability 模型并存，语义不一致
2. route 层授权覆盖不一致；service/worker/MCP 调用可能绕过 HTTP 检查
3. 对象级权限（claim/artifact/run/report 等）依赖零散实现
4. human action token 是共享环境变量，未绑定 actor/action/resource
5. Agent / Tool / plugin 权限未统一进入同一授权模型
6. allow/deny 决策缺少统一审计和负向测试
```

> 注：route 层统计为粗略 AST 检查，不代表其余路由完全没有保护；
> 它们仍可能有登录、workspace 或 before_request 检查。

---

## 3. 执行前置门禁

在进入本授权计划的实现阶段之前，先完成以下三个前置问题。G1-G3 当前
均已关闭，A0-A8 标记为 `PENDING`，可以从 A0 开始。

| Gate | 问题 | 当前状态 | 关闭条件 | 责任人 |
|---|---|---|---:|---|
| G1 | 6 个 import cycles | DONE | import-map `cycles = 0`，无新增 cycle；必要时记录不可消除原因 | 架构 |
| G2 | 14 个 capability `sdd` 引用为空 | DONE | 所有 capability 的 `sdd` 非空且路径可解析；capability_guard 校验通过 | 文档 / 治理 |
| G3 | 66 个 tests skipped | DONE | 默认测试套件 `skipped = 0`；环境依赖测试改为 env_gated，运行方式见 docs/testing/ENVIRONMENT-GATED-TESTS.md | 测试 / 平台 |

G1 原始 cycle 分组（已关闭）：

```text
db.pg_pool ↔ observability.trace_store ↔ observability.tracing
claims.pg_write ↔ claims.service
agents.bio_code ↔ dsh_acp ↔ ts_agent
search.hybrid_search ↔ pg_paragraph_retriever ↔ reranker
search.agentic_search ↔ unified_retriever
imports.paper_lane ↔ pipeline.builtin ↔ pipeline.registry
```

---

## 4. 授权实施计划表

| Phase | Priority | Scope | Required action | Acceptance | Effort | Status |
|---|---|---|---:|---|---:|---|
| G1 | P0 | Import graph | Break all 6 cycles; preserve layer direction | `import-map cycles = 0` | L | DONE |
| G2 | P0 | Capability manifest | Fill 14 missing SDD references; make references resolvable | 19/19 capabilities have valid `sdd` | S | DONE |
| G3 | P0 | Test suite | Classify and fix 66 skipped tests | `2783 default tests, skipped=0`; env-gated tests documented | M | DONE |
| A0 | Critical | Authorization inventory | Build endpoint/resource/action matrix; classify user/service/agent and high-risk actions | Inventory reviewed; high-risk endpoints identified | S | DONE |
| A1 | Critical | Policy core | Introduce one `Decision` + `authorize(principal, action, resource)` interface; unify legacy action map and capability model; default deny | Unit tests for allow/deny/unknown action/unknown resource | M | DONE |
| A2 | Critical | Principal propagation | Carry principal/actor through route -> service -> worker/MCP; reject implicit/anonymous sensitive operations | Negative service tests; no "actor string only" on high-risk paths | M | DONE |
| A3 | Critical | High-risk enforcement | Enforce authorization at route boundary and service boundary for claims, arbitration, artifacts, RAG, Bio, tenancy, import/export, plugin/MCP | Each high-risk endpoint has allow + deny tests; audit records denial | L | DONE |
| A4 | High | Object-level ACL | Define resource ownership/workspace/visibility and list/detail filters; prevent cross-workspace IDOR | Cross-workspace negative tests; list and detail match policy | L | DONE |
| A5 | High | Human approval binding | Bind human confirmation to actor/action/resource/nonce/expiry/approval record; keep approval separate from RBAC | Replay, wrong actor, expiry, wrong resource are rejected | M | DONE |
| A6 | High | Agent / Tool / plugin authorization | Map agent, ToolContract, ToolRelease, plugin and worker actions to policy; no agent escalation by default | Agent/tool positive and negative tests; no privilege escalation | M | DONE |
| A7 | High | Policy audit & rollout | Standard allow/deny audit fields; metrics; feature flags for staged enforcement; document compatibility | Denials are observable; rollout can be staged without silent bypass | M | DONE |
| A8 | Medium | Legacy cleanup | Retire redundant `authorize` paths and duplicated role checks after migration | One documented policy path; no dead authorization code | M | DONE |

---

## 5. 设计约束

### D1：单一策略接口

新增统一判断接口，例如：

```python
decision = authorize(principal, action, resource)
```

`Decision` 至少包含：

```text
allowed
reason
policy
actor
action
resource
```

调用方不得自行重新实现 allow/deny 逻辑。

### D2：默认拒绝

以下情况必须拒绝并审计：

```text
缺少 principal
未知 action
未知 resource scope
跨 workspace
角色不足
资源不存在或不可见
```

### D3：认证、授权、批准三层分离

```text
session/token 认证
  -> 授权判断
  -> 必要时人工批准
  -> 领域契约 / gate
```

`require_human_action()` 不能作为唯一授权手段。

### D4：敏感操作 service 层也必须能检查

路由层负责快速拒绝和用户反馈；service 层负责保证执行边界。
脚本、worker、MCP、agent 调用不能依赖 HTTP 层保护。

### D5：保持个人版和本地路径可用

显式支持单用户/本地模式，但不能通过隐式空 principal 绕过授权。
模式必须在启动配置和审计中明确。

### D6：不引入过度复杂的策略引擎

本阶段优先使用：

```text
role + capability + resource scope + object ACL
```

暂不引入 OPA / 外部 PDP / 企业 SSO。

---

## 6. 目标能力模型

第一批统一 action / capability 语义：

```text
read
write
review
finalize
publish
release
execute_run
manage_members
manage_workspace
manage_tenant
manage_plugin
invoke_agent_tool
export_data
```

资源范围：

```text
platform
tenant:<id>
workspace:<id>
library:<id>
resource:<type>:<id>
```

当前 capability 模型继续作为角色能力来源，但需要和 legacy action 做
显式映射，不能各自维护一套无法核对的规则。

---

## 7. 验收标准

授权计划完成时至少满足：

```text
所有 high-risk endpoint 有 action+resource 策略
所有 high-risk service 调用有可执行的授权检查
跨 workspace / 跨对象访问均被负向测试覆盖
human approval 绑定具体操作，可防止重放和代用
policy allow/deny 有统一审计记录
legacy authorize 与 capability 的迁移关系有文档和测试
agent / tool / plugin 不存在默认提权路径
```

门禁建议：

```text
新增 API 必须登记 action/resource
新增 capability 必须有可解析的 falsify
敏感 service 的函数签名必须能获得 principal/授权上下文
```

---

## 8. 执行条件

G1-G3 已全部关闭：

```text
G1 import cycles    0
G2 capability sdd   19/19
G3 skipped tests    0
```

A0/A1/A2 已完成；测试运行管理 T0-T9 与 unittest layering 已完成，A3 已关闭，A4 已关闭，A5 已关闭，A6 已关闭，A7 已关闭，A8 已关闭。

## 9. 当前执行状态

```text
A2 principal propagation  DONE
A3 high-risk enforcement  DONE
```
