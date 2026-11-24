# HITL Architecture v1

> 版本：`hitl-architecture-v1`
> 日期：2026-11-24
> 状态：architecture baseline（单用户 research preview）
> 适用范围：SciPal 单用户科研工作台，DSH 作为可替换编排器

## 1. 核心原则

```text
人和系统不是同一个权限层
DSH 负责编排，不负责科学判断
SciPal 负责领域状态与证据，不负责最终价值判断
人负责判断、选择、批准与责任
```

三条硬边界：

```text
1. candidate 不会自动变成 claim
2. accepted claim / artifact 不允许依赖 ephemeral 存储
3. 证据链必须可定位；anchor_stale 默认不可用
```

## 2. 权威与职责

| 角色 | 负责 | 不负责 |
|---|---|---|
| Human | 定义假说、审阅候选、确认 claim 文本、写 assessment、裁决 | 让系统替自己承担科学责任 |
| DSH | 任务编排、MCP 调用、UI/交互 | 保存证据、决定 claim 是否成立 |
| SciPal API | 领域状态、证据、检索、审计 | 自动接受 hypothesis |
| Scheduler | 何时/执行哪个已登记任务 | 内容取舍、truth judgment |
| MCP | 薄转发 | 业务逻辑、数据库写路径 |

## 3. 五个 HITL 点

### H1 — 定义假说与机制

```text
hypotheses
hypothesis_versions (append-only)
hypothesis_mechanisms
```

`hypothesis_versions` 是 append-only；`current_version` 只是指针。
每次版本写 `content_hash`，不覆盖历史。

### H2 — 审阅候选

```text
proposed -> accepted
         -> rejected
         -> deferred
deferred -> proposed   （只允许显式 reopen）
accepted -> terminal（deprecated 未实现）
```

`relation_proposed` 始终是 proposal，不是最终 claim 关系。

H2 的 `defer` 表示“候选保留，等待更多证据/claim”，不是 task 的 `waiting_human`。

### H3 — 确认 claim 草稿

H3 不是“确认最终真理”，而是：

```text
candidate
  + 人工 claim_text
  + relation
  -> claim_card(status=draft)
  + claim_card_evidence
  + hypothesis_claims
```

硬约束：

```text
promote 必须由人提供 claim_text
claim 至少绑定 1 条可锚定 evidence
candidate 不能自动变成 claim
```

### H4 — 个人 assessment

```text
working_supported
working_refuted
working_inconclusive
parked
```

这是一次 assessment 快照，不是 claim 状态机。
新 assessment 追加，不覆盖历史；不自动把 claim 改成 accepted。

### H5 — 证据仲裁

```text
accept_main
accept_side
reject_rerun
disputed
```

仲裁只写 ticket / event，不直接改写最终 claim 真相。

## 4. Promote 与 S4 的时序

已选语义：

```text
H3 promote -> claim draft + evidence
S4        -> promote 之后的只读聚合
```

S4 输出：

```text
support / oppose / neutral / unknown
mean_strength
journals
corpus snapshot
evidence_level = not_available
truth_score = not_available
```

S4 不是 H3 的前置门。
理由：很多 claim 一开始只有一条证据；要求完整聚合后再入库会阻塞正常研究流程。

后续如需“accepted claim”，应增加独立状态门，而不是把 S4 塞进 H3。

## 5. HITL 两条回路

### A. Task-level HITL

```text
worker -> waiting_human
approve -> queued
rerun   -> queued
reject  -> failed
dispute -> waiting_human
```

作用对象：`agent_tasks`。

### B. Candidate-level HITL

```text
candidate proposed
  -> accepted / rejected / deferred
  -> accepted 后进入 claim draft / artifact
```

作用对象：`hypothesis_candidates`。

两条回路不共用一个状态字段，也不能互相替代。

## 6. Scheduler 边界

```text
scheduler 决定：
  何时执行
  执行哪个已登记 task
  重试 / lease / idempotency

scheduler 不决定：
  claim 是否成立
  候选是否 accepted
  哪个 hypothesis 正确
```

`watch` 选择 active hypothesis 的最新 query，是范围选择，不是内容裁决。
它只排 `hypothesis_collect` task，结果仍是 `proposed`。

## 7. 存储边界

```text
scipal_core
  hypotheses / candidates / claims
  assessments / events / tasks
  artifact_manifest (pointer catalog)
  audit / tenancy (future)

scipal_rebuild
  papers / sentences
  sentence/page/bbox anchors

scipal_code / docs
  code/document derived stores

scipal_trace
  task events only
  JSONL fallback / retention

scipal_artifacts
  artifact_payloads (content bytes)
```

规则：

```text
manifest 不是内容库
candidate rows 不写 trace
trace 不是业务库
不做跨库联邦索引
```

## 8. Artifact 存储模式

```text
ephemeral   只能 draft
private     可 accepted
classified  默认，可 accepted
```

`accepted` 不允许 `ephemeral`。
manifest 在 core，payload 在 `scipal_artifacts`，通过 `artifact://<id>` 关联。

## 9. DSH 版本语义

```text
installed build: DSH 24.21.0
update channel:  nightly
auto-update:     disabled / manual
```

锁定的是安装的二进制版本，不是 nightly 通道。
升级必须通过 `scripts/dsh_bridge_smoke.py` 和 `docs/ops/DSH-version-lock.md`。

## 10. 其他约束

### Guard policy 来源

`scipal-guard` 的实体词表来自 PubTator3 + HGNC + MeSH + openFDA；版本/hash/来源/审批状态在 `services/quality/data/lexicon_manifest.json`，详见 `docs/architecture/Guard-Policy.md`。

### Sandbox provenance

`sandbox` 默认断网；artifact 输出带 sha256。
代码 snapshot 的 commit/ref 由 `scipal_code` 记录，不把 sandbox 执行结果自动当成可信代码。

### Retention

`agent_tasks` 在 `scipal_core`，不受 `scipal_trace` 的 90 天 retention 影响。
dispute / decision 理由需要单独的保留策略，不能只依赖 trace。

### Tenancy

当前是单用户、单 workspace：

```text
workspace_id = ws_default
tenancy / role = future-ready, not active
```

不要把 `workspace_id` 误读为当前安全边界。

## 11. 一句话

```text
判断权属于人
状态机约束系统
证据链约束结论
DSH 只负责编排
```
