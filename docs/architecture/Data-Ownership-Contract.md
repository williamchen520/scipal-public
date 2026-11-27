# 数据所有权契约（M5a）

日期：2026-11-27
定位：M5 的第一步，只定义所有权，不做物理 schema 迁移。
基线：`dev@c17a593`

## 1. 原则

```text
一个事实只有一个 owner
owner 独占写权限
其他上下文只能通过 Port / Snapshot / Event 读取
跨 schema join 视为违规
public / lib_ws_default 的重复表是 legacy，不是目标
```

## 2. 目标 Schema

| Context | 目标 Schema | 拥有的事实 |
|---|---|---|
| Platform | `platform` | 用户、workspace、权限、审计信封、outbox |
| Evidence | `evidence` | 论文、章节、句子、锚点、导入、在线候选 |
| Claims | `claims` | claim、claim evidence、claim event、formal gate |
| Arbitration | `proposals` | proposal、draft、batch、regeneration、proposal audit |
| Publication | `publication` | artifact、revision、rendition、viewpoint、publication gate |
| Release | `release` | release approval、DOI、citation |
| Review | `review` | review project、screening、risk of bias、adjudication |
| Watch | `watch` | watch profile、journal、run、seen |
| Experiments | `experiments` | experiment、protocol、run、signature |
| Research | `research` | hypothesis、note、project link |

## 3. 当前表归属（legacy）

| 当前 Schema | 当前表/前缀 | Owner | 目标 |
|---|---|---|---|
| `auth` | users / workspaces / memberships / roles / permissions | Platform | `platform` |
| `public` | `users`, `workspaces`, `memberships`, `audit_*` | Platform | `platform` |
| `public` | `papers`, `paragraphs`, `sentences`, `online_*`, `import_*`, `ingest_*`, `libraries` | Evidence | `evidence` |
| `public` | `claims`, `claim_*`, `evidence_rows` | Claims | `claims` |
| `public` | `review_*`, `screening_*`, `risk_of_bias`, `adjudications` | Review | `review` |
| `public` | `artifact_*`, `project_artifacts`, `rag_artifacts` | Publication | `publication` |
| `public` | `watch_*` | Watch | `watch` |
| `public` | `experiment_*`, `protocol_*` | Experiments | `experiments` |
| `public` | `hypothesis_*`, `notes`, `projects`, `tasks` | Research / Platform | `research` / `platform` |
| `lib_ws_default` | `claim_*` | Claims | `claims` |
| `lib_ws_default` | `proposal_*`, `regeneration_*`, `viewpoint_*` | Arbitration / Publication | `proposals` / `publication` |
| `lib_ws_default` | `review_*`, `screening_*`, `risk_of_bias`, `adjudications` | Review | `review` |
| `lib_ws_default` | `watch_*` | Watch | `watch` |
| `lib_ws_default` | `experiment_*`, `protocol_*` | Experiments | `experiments` |

## 4. 写权限规则

```text
Claims owns:
  claim_cards, claim_card_evidence, claim_card_events

Arbitration owns:
  proposal_drafts, claim_proposals, proposal_evidence, proposal_audit,
  proposal_batches, proposal_operations, regeneration_tasks

Publication owns:
  artifact_manifest, artifact_revisions, artifact_manifest_events,
  viewpoint_entries, viewpoint_index, viewpoint_outbox

Platform owns:
  public.audit_events
  future audit outbox

Review owns:
  review_projects, review_project_papers, review_events,
  screening_decisions, risk_of_bias

Watch owns:
  watch_profiles, watch_profile_journals, watch_runs, watch_items, watch_seen
```

禁止：

```text
Publication 直接 UPDATE claim_cards
Arbitration 直接 INSERT viewpoint_entries
Claims 直接读 artifact_manifest
Review 直接改 claim_cards
Watch 直接写 papers
```

## 5. 跨域契约

| 提供方 | 契约 | 消费方 |
|---|---|---|
| Claims | `ClaimSnapshot` | Publication, Arbitration |
| Evidence | `EvidenceRef` | Claims, Arbitration, Publication |
| Arbitration | `ProposalApproved` / ViewpointPublisher | Publication |
| Publication | `ArtifactSnapshot` / `PublicationRecord` | Release |
| Release | `ReleaseRecord` | Integrations |
| Platform | `AuditEvent` | all |

## 6. 迁移顺序

```text
M5a 本契约（当前）
M5b 只迁移 Claims + Publication 到独立 schema
M5c 迁移 Arbitration + Review
M5d 迁移 Watch + Experiments
M5e 清掉 public / lib_ws_default 重复表
```

不在 M5a 做：

```text
不建新 schema
不迁移数据
不删除 public 表
不改连接搜索路径
```

## 7. 验收

```text
每张新表必须能指到一个 owner
跨上下文写表为零
跨 schema join 为零
旧重复表有明确退役计划
```

## 8. 结论

M5 的问题不是“表多”，而是：

```text
public 和 lib_ws_default 各有一套相似表
owner 没有写在任何地方
读路径靠 search_path 隐式决定
```

M5a 先把 owner 写清；M5b 再动 Claims / Publication。
在 owner 未稳定前，不做物理迁移。
