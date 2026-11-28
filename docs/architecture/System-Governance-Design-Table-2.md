# 系统治理设计表 2

主题：SciPal Context Map 与依赖矩阵
范围：架构治理设计，不新增代码、不改 schema。
现状基线：31 blueprints / 366 route+method；17 个路由分组，分组不等于限界上下文。

## 表 1：Context Map

| Context | 核心职责 | 拥有的聚合/状态 | 主要入口 | 上游 | 下游 |
|---|---|---|---|---|---|
| Evidence / Corpus | 文档、章节、句子、锚点、检索 | paper, sentence, anchor, retrieval index | search / evidence / ingest | Platform | Claims, Arbitration |
| Claims | 当前研究结论、证据关系、formal gate、decision | Claim, ClaimEvidence, ClaimEvent | claims | Evidence, Platform | Arbitration, Publication |
| Arbitration | 候选提案、草稿、批量评审、重生成、审计 | Proposal, Draft, ReviewBatch, RegenerationTask | claim-proposals | Claims, Evidence, Platform | Publication |
| Publication | artifact、rendition、publication gate、KB、viewpoint | Artifact, Rendition, Viewpoint | artifacts | Claims, Arbitration, Evidence, Platform | Release |
| Release / Identity | release approval、DOI、citation | ReleaseRecord, DoiIdentifier | artifacts release / zenodo | Publication, Platform | Integrations |
| Platform | 用户、workspace、审计信封、outbox、配置 | AuditEvent, OutboxEvent | internal | none | all |
| Integrations | DSH、MCP、Zenodo、外部检索/存储适配 | adapter state only | MCP / DOI / external | Platform, ports | external |
| Read Models / UI | 面向人的查询视图，不拥有领域事实 | projections only | pages / query APIs | all via read ports | human |

## 表 2：目标依赖矩阵

图例：

```text
→  允许的直接依赖（通过接口/快照）
P  只允许通过 Port / Snapshot
E  只允许通过领域事件 / outbox
S  Shared Kernel（仅 Platform 基础类型）
X  禁止
—  无依赖
```

| 依赖方 ↓ / 被依赖 → | Evidence | Claims | Arbitration | Publication | Release | Platform | Integrations |
|---|---|---|---|---|---|---|---|
| Evidence | — | X | X | X | X | S | — |
| Claims | → | — | X | X | X | S | — |
| Arbitration | P | P | — | X | X | S | — |
| Publication | P | P | E | — | X | S | — |
| Release | — | — | — | P | — | S | E |
| Platform | — | — | — | — | — | — | — |
| Integrations | — | — | — | — | P | S | — |
| Read Models | P | P | P | P | P | S | — |

关键规则：

```text
依赖只能向下游流动
Publication 不得直接 SELECT claims.*
Arbitration 不得直接 UPDATE artifacts.*
Release 不得直接读 proposal 表
Integrations 不得反向调用领域写服务
Read Model 不得写领域表
```

## 表 3：当前耦合热点

| 编号 | 热点 | 现状 | 风险 | 目标 |
|---|---|---|---|---|
| C1 | Publication ↔ Claims | publication gate 直接回查 claim/evidence | 双向耦合，claim 改字段会破坏发布 | `ClaimSnapshotPort` |
| C2 | Review → Viewpoint | batch approve 直接写 viewpoint_entries/outbox | 仲裁域拥有发布域数据 | `ProposalApproved` 事件 |
| C3 | Claims ↔ Artifact | claim sign-off 创建 artifact，artifact 又引用 claim | 流程跨域、事务边界模糊 | 明确 `ClaimSnapshot` + `PublicationCandidate` |
| C4 | Evidence 双模型 | claim_card_evidence.quote 与 proposal_evidence.tree_json | 同一事实两种表示 | 统一 `EvidenceRef` |
| C5 | 审计四套 | claim events / proposal audit / artifact events / outbox | 审计口径不一致 | 统一 `AuditEvent` 信封 |
| C6 | 共享 schema | 所有表在 `lib_ws_default` | 跨域 SQL 无法禁止 | 按上下文分 schema |
| C7 | Route 编排 | route 直接组合多个 service/DB 操作 | 业务规则散落 | transition service + port |
| C8 | 状态语义重叠 | claim scope/status、proposal state、artifact state | 双事实源 | 每个聚合唯一状态机 |

## 表 4：目标状态所有权

| 状态 | 唯一所有者 | 其他上下文获取方式 |
|---|---|---|
| Claim scope/status/decision | Claims | ClaimSnapshot |
| Evidence anchor/tree | Evidence | EvidenceRef |
| Proposal state | Arbitration | ProposalSnapshot |
| Artifact state/scope | Publication | ArtifactSnapshot |
| Viewpoint | Publication | ViewpointSnapshot |
| Release/DOI | Release | ReleaseRecord |
| Audit event | Platform | Audit API / event stream |
| Outbox | Platform | worker |

禁止：

```text
claim_cards.status 由 artifact/review 代码更新
proposal state 由 route 直接 UPDATE
viewpoint 由 review service 直接 INSERT
DOI 由 artifact 表字段表达
```

## 表 5：跨域契约

| Port / Event | 提供方 | 消费方 | 载荷 |
|---|---|---|---|
| `ClaimSnapshotPort` | Claims | Publication | claim_id, version, text, evidence_ref, scope, status, hash |
| `EvidenceRefPort` | Evidence | Claims, Arbitration, Publication | root_id, source_kind, anchor, tree_hash |
| `ProposalApproved` | Arbitration | Publication | proposal_id, claim_id, evidence_hash, approved_at |
| `ArtifactPublished` | Publication | Release | artifact_id, content_hash, citation |
| `ReleaseApproved` | Release | Integrations | release_id, DOI target, artifact hash |
| `DoiRegistered` | Integrations | Release | doi, concept_doi, record_url |
| `AuditEvent` | Platform | all | actor, action, aggregate, before/after, batch/task |

约束：

```text
Port 输入输出必须是不可变 DTO
事件必须带 schema_version 和 idempotency_key
禁止把 ORM/DB row 直接跨上下文传递
```

## 表 6：迁移顺序

| 阶段 | 边界 | 动作 | 退出条件 |
|---|---|---|---|
| M1a | Claims / Publication | ClaimSnapshotPort + publication 去直查 claim | 已实现端口，Publication 不再 import claim 表 |
| M1b | Claims / Publication | 持久化 artifact.source_claim_snapshots | 已实现；新 artifact 使用冻结快照 |
| M2a | Arbitration / Publication | ViewpointPublisher 端口替代直接写 viewpoint | 已实现；review 不写 publication 表 |
| M2b | Arbitration / Publication | ProposalApproved 异步事件 | 待评估 |
| M3 | Evidence | 统一 EvidenceRef，claim/proposal 共用 | 不再有双 evidence 模型 |
| M4 | Platform | 统一 AuditEvent + outbox | 审计四套收敛为一套 |
| M5 | Schema | 按上下文拆 schema | CI 禁止跨 schema join |
| M6 | Read Models | UI 只读 projection API | route 不再拼跨域 SQL |

不要先拆 Arbitration；它依赖 Claims、Evidence、Publication，先拆会把耦合搬到新地方。

## 表 7：架构适应度函数

| 检查 | 目标 | CI 行为 |
|---|---|---|
| 跨上下文 import | 0 | block |
| 跨 schema SQL | 0 | block |
| 聚合状态写入口 | 每个聚合 1 个 | block |
| route 直接写状态表 | 0 | block |
| 跨域 ORM row 传递 | 0 | block |
| 审计字段完整性 | 100% | block |
| 事件 schema_version | 100% | block |
| 未登记 capability | 0（新能力） | warn → block |

## 表 8：风险

| 风险 | 对策 |
|---|---|
| 大重写失控 | 按 M1–M6 小步迁移 |
| 双写过渡期 | 明确 old/new 单一事实源，禁止双读 |
| schema 拆分迁移风险 | 先 view/port，后物理迁移 |
| 事件重复消费 | idempotency_key + outbox |
| UI 提前耦合 | read model 只读 projection |
| 单人维护成本 | 只治理高频/高耦合边界，不追求全量完美 |

## 表 9：结论

```text
SciPal 应保持模块化单体
先治理 Claims / Publication 和 Arbitration / Publication 两条最痛边界
Evidence 统一引用模型
Platform 统一审计和 outbox
最后再拆 schema 和 UI
```

判断标准不是“模块数量”，而是：

```text
每个事实只有一个所有者
每条跨域路径只有一种方式
每个状态只有一个写入口
```
