# SciPal Audit Chain v2 — 设计稿

> 状态：设计稿，尚未授权实施
> 日期：2026-12-19
> 范围：代码生产能力、BioAgent/BioRun、人工授权、参数版本和结果失效
> 相关：[Bio-Agent-Code-Boundary-Table](Bio-Agent-Code-Boundary-Table.md)、[Functional-Map](Functional-Map.md)、[Open-Source Code Capability Review](Open-Source-Code-Capability-Review-2026-12-19.md)

## 0. 结论

SciPal 现有的 `public.audit_events` 哈希链是正确的基础，不需要推倒重来；但需要一次范围上的升级：

```text
从“记录系统发生了什么”
到“记录谁基于什么证据、对哪个对象、在什么规则和授权下，改变了什么状态”
```

新审计链要同时回答：

```text
谁做的？
对哪个对象和哪个版本做的？
依据哪些证据？
经过哪条规则？
被谁、在什么范围内批准？
参数/代码/环境变化后，结果是否仍然有效？
```

## 1. 当前审计链

### 1.1 已有的基础

`services/governance/audit.py` 已经提供：

```text
AuditEvent
  event_id / workspace_id / aggregate_type / aggregate_id
  action / result / actor_id
  before / after / reason
  evidence_root_id / task_id / run_id / plugin_id / correlation_id
  metadata
  created_at

append_audit()
  prev_hash + canonical event -> HMAC-SHA256 event_hash
```

`deploy/sql/097_audit_events_chain.sql` 还有：

```text
audit_events 只能追加
UPDATE / DELETE 被 trigger 阻止
hash chain 可以验证
```

这些应该保留。

### 1.2 当前覆盖情况

已有统一审计写入的领域包括：

```text
claims
proposals
arbitration
artifacts
papers
scheduler HITL / worker
plugins
tenancy lifecycle / support access
```

当前代码中，代码能力链路的关键状态主要保存在领域表：

```text
code_workspaces
code_derivations
bio_tool_releases / ToolRegistry
experiment_runs / BioRun
```

但没有完整写入统一 `public.audit_events` 链。

### 1.3 当前缺口

```text
1. code_workspace / code_derivation / tool_release 的关键状态转换
   没有对应的 append_audit 事件。

2. freeze_derivation() 接收 actor，
   但 update_derivation_status() 的 SQL 没有记录 actor；
   “谁冻结了 derivation”无法从记录中可靠证明。

3. human_action.require_human_action() 审计拒绝（denied），
   但不记录成功审批；
   当前 token 也没有绑定 action / target / digest / scope / expires。

4. CodeProposal.parameters / critical_parameters 已存在，
   但没有独立的 parameter_digest；
   无法机器判断结果是否仍对应当前参数。

5. bio_code_author worker 的 task result 和 task trace
   不是统一 audit event；
   无法从统一审计链直接还原
   provider -> model -> proposal -> candidate -> approval 的过程。

6. check_audit_coverage.py 主要检查 audit_events 是否非空、
   aggregate_type 是否包含指定领域；
   还不能检查“代码能力关键事件是否都发生”。
```

## 2. 设计目标

### 2.1 必须保证

```text
G1 不能自批：agent/provider/worker 不能批准自己的输出
G2 对象绑定：审批和结果必须绑定到具体 digest
G3 状态明确：PASS / FAIL / INCOMPLETE / UNKNOWN / NOT_APPLICABLE
G4 不能把未知当通过
G5 参数变化可检测：parameter_digest 改变 -> 结果 stale
G6 checkpoint 与 approval 分层
G7 审计 append-only，可验证 hash chain
G8 DSH 只是可选 provider，审计不能依赖 DSH
G9 人保留最终责任和最终批准权
```

### 2.2 非目标

```text
不用 audit_events 代替 evidence
不把 checkpoint 当作审批
不记录原始敏感数据
不让审计写入失败后静默继续
不要求所有动作都使用同一粒度的审批
不把 DSH 或任何外部 provider 作为审计权威
```

## 3. 领域对象和四种记录

必须区分四种记录，不能混用：

```text
State table       当前状态是什么
Checkpoint        运行可以从哪里恢复
Approval          人授权了什么动作/对象/范围
Audit event       谁在什么条件下把什么状态从 A 改成 B
```

关系：

```text
Human
  -> Approval
  -> GateResult
  -> State change
  -> AuditEvent
  -> Checkpoint reference
```

### 3.1 State table

```text
code_workspaces / code_derivations / tool_releases / experiment_runs
```

它们回答“现在是什么”，不单独承担完整审计责任。

### 3.2 Checkpoint

```text
checkpoint_id
workspace_id / run_id / node_id
state_digest
created_at
resumable
```

Checkpoint 只表示状态可恢复，不表示被批准。

### 3.3 Approval

```text
approval_id
workspace_id
actor_id
action
target_type / target_id / target_digest
scope
expires_at
nonce
single_use
used_at
created_at
state
audit_event_id
```

高风险动作必须引用 approval_id；Approval 的创建、使用、过期都需要写审计事件。

### 3.4 Audit event

Audit event 是不可变事件；对象状态可以变化，事件不能变化。

## 4. 审计事件 v2

### 4.1 建议的新字段

在现有 `AuditEvent` 基础上，建议增加或明确以下语义：

```text
event_version          现有事件 = v1；新事件 = v2
actor_type             human | agent | provider | worker | system
auth_method            session | approval | service_token
object_digest          被操作对象的摘要
code_digest            代码摘要
patch_hash             代码 patch 摘要
parameter_digest       effective parameters 摘要
environment_digest     环境/镜像/依赖摘要
evidence_refs          证据引用列表
gate_id / rule_id      gate/rule 标识
gate_status            PASS/FAIL/INCOMPLETE/UNKNOWN/NOT_APPLICABLE
approval_id            引用的 approval
approval_scope         授权范围
approval_expires       授权过期时间
checkpoint_id          关联 checkpoint
parent_event_id        事件链中的父事件
policy_version         执行的策略版本
```

### 4.2 兼容现有 hash chain

不能直接改变已有事件的 canonical 形式，否则旧事件无法通过校验。

建议：

```text
audit_events.event_version 默认 1
旧事件继续使用 v1 canonical
新事件使用 v2 canonical
event_hash 计算和验证都按 event_version 选择 canonical
新字段在 v2 中参与 hash
```

旧事件不重写，`prev_hash` 仍然连续连接；v1 -> v2 的过渡在链上可见。

### 4.3 示例事件

```json
{
  "event_version": 2,
  "event_id": "evt_...",
  "aggregate_type": "code_derivation",
  "aggregate_id": "deriv_...",
  "action": "code.derivation.frozen",
  "result": "approved",
  "gate_status": "PASS",
  "actor_type": "human",
  "actor_id": "user_...",
  "auth_method": "approval",
  "object_digest": "sha256:...",
  "parameter_digest": "sha256:...",
  "code_digest": "sha256:...",
  "approval_id": "appr_...",
  "approval_scope": "freeze:deriv_...",
  "evidence_refs": ["E1", "E2"],
  "task_id": "task_...",
  "run_id": "run_..."
}
```

## 5. 代码能力事件目录

### 5.1 CodeProposal / CodeWorkspace

| 事件 | 触发 | 必要字段 |
|---|---|---|
| `code.proposal.created` | provider 返回候选 | provider/model, target_paths, evidence_refs, parameters, parameter_digest |
| `code.workspace.created` | 创建工作区 | base_snapshot_id, base_tool_release |
| `code.derivation.candidate_created` | proposal 进入 candidate | code_workspace_id, proposal_id, patch_hash, code_digest, parameter_digest, test_status=not_run |
| `code.derivation.test_attested` | 沙盒签名结果 | derivation_id, test_status, tests_digest, attestation_key_id, proposal_digest |
| `code.derivation.frozen` | 人工冻结候选 | derivation_id, actor, approval_id, source code_digest |
| `code.derivation.rejected` | 人工拒绝 | reasoning, approval_id（如适用） |

### 5.2 ToolRelease / promotion

| 事件 | 触发 | 必要字段 |
|---|---|---|
| `tool.release.draft_created` | 创建 draft release | tool_id/version, derivation_id, contract_hash, sbom_hash, object_digest |
| `tool.release.approved` | 批准 release | actor, approval_id, object_digest, before/after status |
| `tool.release.retired` | 退役 release | actor, approval_id, object_digest |

### 5.3 BioRun / execution

| 事件 | 触发 | 必要字段 |
|---|---|---|
| `bio.run.started` | run 开始 | run_id, tool_release, code_digest, parameter_digest, environment_digest |
| `bio.step.gate_decided` | 步骤 gate 决策 | step_id, gate_id, gate_status, rule_id, approval_id（如适用） |
| `bio.run.completed` | run 完成 | artifact_refs, evidence_refs, output_digest |
| `bio.run.failed` | run 失败 | error_class, error_code, retryable, checkpoint_id |
| `bio.run.invalidated` | 参数/代码/环境/证据变化 | old_digest, new_digest, reason |

### 5.4 Human approval

| 事件 | 触发 | 必要字段 |
|---|---|---|
| `human.approval.issued` | 人创建授权 | approval_id, action, target_digest, scope, expires, nonce |
| `human.approval.used` | 授权被消费 | approval_id, action, target_digest, audit_event_id |
| `human.approval.expired` | 授权过期 | approval_id, expires_at |
| `human.approval.denied` | 授权被拒绝 | reason, action, target |

## 6. 五态 gate

### 6.1 状态定义

```text
PASS            声明的规则在给定输入上通过
FAIL            规则明确不成立
INCOMPLETE      证据/输入/字段不足，无法完成
UNKNOWN         检查无法执行，结果未知
NOT_APPLICABLE  配置明确说明该规则不适用
```

### 6.2 强制规则

```text
UNKNOWN 不得当作 PASS
INCOMPLETE 不得当作 PASS
NOT_APPLICABLE 不得计入“已验证”
gate 的 PASS 只代表声明的规则通过
PASS 不代表科学结论成立
```

### 6.3 与现有 result 的关系

```text
AuditEvent.action/result 保留动作级结果
GateResult 单独记录在 gate_status/rule_id 中
不要把 approval approved 和 gate PASS 混为一个字段
```

## 7. Approval 与 checkpoint 分离

### 7.1 高风险动作

建议以下动作必须 object-bound approval：

```text
tool.release.approve
code.derivation.freeze
tool.release.retire
bio.run.release
policy.change
unseal
```

低风险动作仍可使用：

```text
human session + 明确的 approve=true
```

但低风险动作也应写 audit event。

### 7.2 关键规则

```text
approval 绑定 target_digest
approval 有 scope / expires / nonce
高风险管理动作 single_use
approval 使用时写 audit_event
approval 不能被 agent/provider 自己签发
```

### 7.3 与现有 human_action 的兼容

```text
当前 require_human_action() 继续作为入口
新路径逐步增加 approval_id 参数
先对工具晋升、derivation freeze、ToolRelease retire 使用 approval
不让所有现有接口一次性迁移
```

## 8. Parameter digest 与结果失效

### 8.1 定义

```text
parameter_digest = sha256(canonical_json({
  effective_parameters,
  units,
  defaults_and_overrides,
  critical_flags,
  reference_versions,
  schema_version
}))
```

`effective_parameters` 至少包含：

```text
name / value / unit / source / default_value / override_value
```

### 8.2 保存位置

```text
CodeProposal:   parameter_digest
CodeWorkspace:  parameter_digest
CodeDerivation: parameter_digest
ToolRelease:    parameter_digest
BioRun:         parameter_digest
Artifacts:      parameter_digest
```

### 8.3 失效规则

```text
如果 critical parameter 变化
  -> result stale
  -> 需要重新验证

如果 code_digest / environment_digest / evidence_refs 变化
  -> 同样标记 stale
```

### 8.4 与 BioTrace / RomicsProcessor 的差异

```text
BioTrace:     文件级变更
RomicsProcessor: steps 字符串比较
SciPal v2:    structured parameter digest + object digest
```

## 9. 审计写入与事务

### 9.1 写入路径

建议业务服务在同一个数据库事务中：

```text
更新 state table
append_audit(event)
提交事务
```

审计失败时：

```text
关键状态变更必须回滚
不能“操作成功但审计丢失”
```

### 9.2 事件来源

```text
代码能力服务直接 append_audit
worker 在任务结果完成时 append_audit
human approval 服务 append_audit
gate 服务 append_audit
```

每个状态转换只写一个主事件；不要在路由和 service 中各写一份。

### 9.3 防重

```text
event_id
aggregate_id + action + object_digest + approval_id
idempotency_key（如适用）
```

## 10. 审计覆盖和验收

### 10.1 代码能力 E2E

```text
provider proposal -> candidate -> sandbox attestation
-> freeze -> ToolRelease draft -> approval
-> audit event sequence 可还原
```

### 10.2 必须测试的场景

```text
- 无 DSH 的 local provider 也能写出 proposal 并保留审计
- derivation freeze 记录 actor / approval / digest
- ToolRelease approval 记录 actor / object_digest / approval
- approval 重用、过期、错误对象被拒绝
- UNKNOWN gate 阻止 promotion
- parameter 改变后旧结果被标记 stale
- audit hash chain 校验通过
- audit coverage 检查包含代码能力事件类型
```

### 10.3 Coverage gate

`scripts/check_audit_coverage.py` 应从“检查 aggregate_type 非空”升级为：

```text
检查必需 event action 存在
检查 code capability / tool release / human approval 事件
检查测试或 fixture 覆盖
```

## 11. 实施顺序

### Phase 0：设计（本文档）

```text
只确定语义
不改数据库
不改接口
```

### Phase 1：事件覆盖和版本化

```text
audit event versioning
新字段 / metadata
code capability 关键事件
human approval 事件
保持旧 hash chain 可验证
```

### Phase 2：Approval 与五态 gate

```text
human_approvals 表
高风险动作接入
PASS/FAIL/INCOMPLETE/UNKNOWN/NOT_APPLICABLE
UNKNOWN 阻断
```

### Phase 3：Parameter digest 与 stale

```text
parameter_digest 计算
CodeProposal / CodeWorkspace / ToolRelease / BioRun 保存
结果失效检查
```

### Phase 4：报告和 UI

```text
审计报告显示 approval、digest、gate status
前端可查看对象版本与 stale 原因
```

## 12. 已确认决策（2026-12-19）

以下 7 项已由人类确认，默认值如下；实现阶段按这些默认值执行，具体数值保持可配置。

### 12.1 审批粒度

```text
高风险动作：action + target_type + target_id + target_digest
  例如 tool.release.approve / code.derivation.freeze /
  tool.release.retire / release.publish / unseal

运行级动作：action + scope + plan/snapshot digest
  用于 BioRun 这类多步骤流程；
  但关键步骤仍检查当前 digest

低风险动作：保持 authenticated human session + approve=true
```

原则：审批绑定对象，不绑定 provider/agent 身份。

### 12.2 approval 过期时间

```text
默认 TTL：24 小时
release / unseal 等高风险动作：可配置为 1 小时
高风险动作：single-use
禁止：无过期 + 可复用的高风险审批
```

优先级：single-use 比短 TTL 更重要。

### 12.3 认证方式

```text
近期默认：
  authenticated human session
  + DB approval record
  + 服务端 HMAC / 审计链签名

高保障可选：
  release-critical / institution 场景
  + 外部 SSH 签名或硬件密钥 + 外部 trust root
```

`actor` 必须来自当前已认证 principal，不能由请求 payload 自报。
如果威胁模型包括恶意服务端，才要求外部签名/trust root。

### 12.4 NOT_APPLICABLE

```text
记录 NOT_APPLICABLE + reason
不计入已验证
NOT_CONFIGURED 单独报告
```

配置缺失不能伪装成 PASS。

### 12.5 审计失败策略

```text
关键状态转换：fail closed，与状态变更同事务
  approval / derivation freeze / tool release / sandbox attestation / promotion / unseal / release

非关键遥测：可以使用 outbox
```

不允许“状态已改变但关键审计没写”。

### 12.6 parameter_digest 范围

```text
scientific_parameter_digest
  所有可能影响科学结果的 effective parameters

critical_parameter_digest
  critical parameters 子集

runtime_parameter_digest
  threads / output path / temp path / log level / timeout

失效策略：
  critical 变化 -> stale，必须重验证
  scientific non-critical 变化 -> stale warning / 人工复核
  runtime 变化 -> 记录，不自动使科学结果 stale
```

避免 `threads=4 -> 8` 这类运行参数导致科学结果全部误判失效。

### 12.7 实施拆分

拆成三个实施 PR，按依赖顺序合并：

```text
PR 1：audit event schema/versioning + 代码能力事件覆盖
PR 2：approval + 五态 gate
PR 3：parameter digest + stale
```

### 12.8 仍需在实现时确认的细节

```text
approval 表的具体主键/索引
event v2 新字段是结构化列还是先写入 metadata
gate 状态与现有 result 字段的映射
```

## 13. 原先的开放问题（保留）

```text
1. 高风险动作的审批粒度：
   按对象、按动作、还是按 run/scope？

2. approval 过期时间默认值：
   单次操作立即过期，还是按小时/天？

3. 认证方式：
   先用数据库 approval + HMAC/服务签名，
   还是直接采用 SSH 签名/外部 trust root？

4. gate 是否必须保存 NOT_APPLICABLE，
   还是允许“未配置即不记录”？

5. 审计失败时：
   关键操作必须失败（推荐），还是允许 outbox 异步补写？

6. parameter_digest 是否包含所有 effective parameters，
   还是只包含 critical parameters？

7. 是否把该设计拆成：
   - PR 1：audit event schema + code capability coverage
   - PR 2：approval model + five-state gate
   - PR 3：parameter digest + stale
```

## 13. 一句话

```text
状态表回答“现在是什么”；
checkpoint 回答“从哪里恢复”；
approval 回答“人批准了什么”；
audit chain 回答“为什么变成这样”。
```

四者必须分开，但必须能通过 digest / approval_id / event_id 连起来。

## 14. 实现状态（2026-12-20）

```text
Audit Chain v2
  event_version / actor / auth_method / digest / gate / approval /
  checkpoint / correlation 字段已落库
  verify_workspace hash chain 已覆盖代码能力与 memory E2E

Human approval
  object-bound + target_digest + scope + expires + single_use
  issued / used / expired / revoked / denied 审计事件
  approve create / revoke HTTP 路由
  optional HMAC-SHA256 外部 trust-root：
    SCIPAL_APPROVAL_TRUST_ROOT_KEY
    SCIPAL_APPROVAL_TRUST_ROOT_KEY_FILE
    SCIPAL_APPROVAL_TRUST_ROOT_PREVIOUS_KEYS
  effective_state 会派生 active / expired
  scripts/sweep_approvals.py 主动扫描到期 approval

Five-state gate
  五态结果持久化
  derivation freeze gate
  tool release gate_evaluated
  unresolved critical parameter freeze gate
  Personal self-approval allowlist

Parameter digest
  parameter / critical / runtime digest
  code / environment / evidence digest
  stale / stale_warning / runtime_changed
  CodeProposal -> candidate patch -> ToolRelease -> BioRun 传播

Parameter facts
  确定性 AST / CLI / YAML / Nextflow / Snakemake 优先
  docs / PDF / LLM 进入 inferred 边界
  记录 origin / confidence / evidence / nullable /
  return_type / unresolved_reason
  LLM duplicate 参数由确定性提取覆盖

Parameter memory
  record / query / hints / invalidate / expire
  hints outcome filter / sort_by created_at|outcome
  scripts/sweep_parameter_memory.py expiry sweeper
  active / invalidated / expired
  BioRun completion 写入
  BioRun planned_json 携带 hints
  审计报告展示 memory 明细、原因和过期时间

Action Unit / checkpoint / gate
  workflow nodes 作为 Action Unit
  ActionUnit adapter 输出 unit_id / version(contract hash)
  checkpoint / branch / human gate 已存在
  bio.steps.initialized / bio.step.approved /
  bio.checkpoint.created 已进入审计链

Audit UI
  approval scope / signature / signature_status /
  effective_state / revocation_reason
  BioRun stale status / memory hint counts / hint details
  parameter memory reason / expires_at

当前验证
  2825 tests, OK (skipped=70)
  146 locked migrations
  469 route+method
  code budget 138458 / warning 150000 / limit 175000
```

### 尚未实现的边界

```text
1. 外部 KMS / 硬件密钥托管尚未接入；
   当前 trust-root 是环境变量或密钥文件中的 HMAC key。
2. ActionUnit 通过 workflow contract adapter 提供 contract-hash 版本；
   决定长期复用 workflow contract，不引入独立表（见 ActionUnit-Decision-2026-12-20）。
```
