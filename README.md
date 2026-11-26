# SciPal — 人在仲裁回路的 RAG 科研工作台

> 本地可部署的科研 RAG 工作台：文献、代码、证据链、综述、artifact 与人工仲裁。
> 当前发布：**v0.1.5-research-preview**；dev 已累积 working/formal scope、artifact payload store、H5 自动开票与 publication gate。
> 1,600+ tests · route/method 计数以 spec_exec/architecture_contract.json 为准 · 10 MCP servers · PostgreSQL 审计账本 · outbox worker · 服务端关闭验证。
> research preview，不是生产服务；不用于临床或受监管决策。

![SciPal 人在仲裁回路的 RAG 科研工作台架构](docs/architecture/assets/scipal-human-in-loop-architecture-v2.png)

> 图：DSH 只编排；SciPal 管领域与证据；H1–H5、working/formal、H5 仲裁与 publication gate 都在人和系统之间显式分层。

---

## 1. 当前状态（2026-11-26）

```text
审计优先检索
  evidence ledger
  claim -> evidence
  provenance / facet / claim audit
  人工 accept / reject / add_evidence / rewrite
  新 ledger 版本 + 服务端 verification + diff
  error lifecycle + outbox worker
  PostgreSQL 审计存储

假说与仲裁
  单用户假说工作台（建立/候选/机制/个人评估）
  hypothesis_versions append-only + based_on_version
  H2 candidate transition guard
  working / formal scope + formal gate
  H5 冲突自动开票（pending）
  HITL 决策历史 append-only

artifact 与 DSH
  artifact_manifest + 独立 scipal_artifacts payload store
  artifact_list/get/promote/export MCP
  publication gate（formal + accepted + formal sources）
  DSH 24.21.0 + 10-server bridge contract
  guard 词表 manifest / sandbox provenance
```

发布物：

```text
SciPal project DOI
  10.5281/zenodo.24546120
  https://doi.org/10.5281/zenodo.24546120

claim artifact DOI
  10.5281/zenodo.24544884

CITATION.cff
examples/audit-ledger-sample.json
docs/papers/Artifact-Release.md
```

当前真实数据仍以本地语料为准；示例审计账本为合成数据：

```text
HCC LAM 论文
  paragraphs   112
  sentences    800
  embeddings   106
  orphan       0
```

HCC 基因组论文：

```text
HTML         720 KB
R 文件       6
License      GPL-3.0-or-later
```

---

## 2. 系统定位

SciPal 不是“一个聊天框 + 一个向量库”。

它是：

```text
检索层
  + 证据层
  + 代码层
  + 控制面
  + 人工裁决
  + working/formal 边界
  + 可追溯导出
```

核心原则：

```text
机器负责召回、组织、重写
人负责判断、选择、批准与责任
系统负责记录、验证、复现
working 负责探索，不冒充 formal
formal 负责对外结论，必须过 gate
```

三条底线：

```text
可定位到具体证据
可修复且改完生效
可出示完整证据链
working 不能静默变成 formal
```

人不是系统外面的“使用者”，而是审计回路的必要节点：

```text
人提出质疑
  -> 系统缩小候选范围
  -> 人选择/打回/补证据
  -> 机器重写
  -> 人复核
  -> 系统验证并关闭
```

```text
不做：
  把 null 变成 0
  把 compile 当 Pass@1
  把 C3 当 C1
  跨 RAG 合并分数
  LLM 会议式投票
  自动吞下整个领域
```

---

## 3. 架构总览

```mermaid
flowchart TB
    H["科研人员 / 审稿人<br/>判断 · 选择 · 打回 · 关闭"]
    A["AI Agent / DSH<br/>检索 · 组织 · 重写"]
    API["Flask API"]
    LEDGER["Evidence Ledger<br/>claim -> evidence<br/>provenance · anchors"]
    SCOPE["Working / Formal scope<br/>working 不可 accepted"]
    ARB["H5 Arbitration<br/>冲突自动开票"]
    ACT["Review Actions<br/>accept / reject / add_evidence / rewrite"]
    OUT["Scheduler + Worker<br/>durable task / sandbox"]
    ART["Artifact manifest + payload<br/>scipal_artifacts"]
    PUB["Publication gate<br/>formal + accepted + sources"]
    VER["Verification / Diff<br/>服务端关闭闸门"]
    DB[("PostgreSQL<br/>core · rebuild · trace · artifacts")]

    H -->|问题 / 质疑 / 选择证据| API
    A -->|MCP / API| API
    API --> LEDGER
    LEDGER --> SCOPE
    SCOPE --> ARB
    SCOPE --> H
    H --> ACT
    ACT --> DB
    ACT --> OUT
    OUT --> A
    A --> LEDGER
    LEDGER --> VER
    VER --> DB
    SCOPE --> ART
    ART --> PUB
    PUB --> H
```

人机分工：

```text
机器：召回、候选、重写、结构验证
人：  判断证据是否成立、选择范围、决定接受/关闭
系统：账本、版本、哈希链、outbox、diff、复现
```

格式润色是另一条通道：**润色不进证据账本**；事实核查和 claim 修改才进账本。

### 数据库边界

```text
scipal_core      业务 / 用户 / 项目 / 审计 / claim / hypothesis / artifact manifest
scipal_rebuild   论文 / 段落 / 句子 / embedding / anchors
scipal_code      代码库 / snapshot / code units / feedback / environments
scipal_docs      文档 RAG
scipal_trace     task events / JSONL fallback / retention
scipal_artifacts artifact payload（独立库，无联邦索引）
```

原则：

```text
物理分库
无跨库外键
逻辑 ID 关联
manifest 在 core，payload 在 scipal_artifacts
读路径不跨库写
写路径按 DSN 最小权限
```

### DSH 版本锁定与 bridge gate

DSH 目前是 nightly，不能把“最新版”当作生产大脑。锁定基线和升级流程见：

```text
DSH:      24.21.0
contract: packages/dsh-scipal/bridge-contract.json
smoke:    scripts/dsh_bridge_smoke.py
servers:  10（含 scipal-artifact）
```

升级前必须：

```text
1. 记录 DSH 版本
2. 备份 DSH profile / cordis.patch.yml
3. 升级 DSH
4. 启动 Docker，确认 deploy-app-1 healthy
5. python scripts/dsh_bridge_smoke.py
6. 在 DSH 中确认 scipal-* 工具可见
7. 全绿后才更新 tested_dsh_version
```

详细步骤与回滚见 [DSH-version-lock.md](docs/ops/DSH-version-lock.md)。
原则：DSH 是可替换编排器；SciPal API、worker、数据库和证据链不随 DSH 版本升级而改写。

### 假说工作台与 DSH 面板

```text
hypothesis
  -> version（append-only，current_version 只是指针）
  -> mechanism
  -> collect candidates（记录 based_on_version）
  -> human review（proposed -> accepted/rejected/deferred）
  -> human promote（必须提供 claim_text）
  -> claim draft + evidence（记录 based_on_version）
  -> personal assessment
  -> read-only evidence aggregation
```

Scope：

```text
working  探索用；不能 accepted；不要求 H5
formal   对外用；过 formal gate 后才能 accepted
```

Formal gate：

```text
claim_text + scope=formal + >=1 evidence
arbitration_state 不是 pending/reviewing/disputed
supports>0 且 opposes>0 且无 ticket -> 首次 accept 自动开 pending H5
```

MCP：

```text
scipal-hypothesis
  hypothesis_create/list/get/action
  hypothesis_candidates/coverage/evidence
```

边界：candidate 不会自动变成 claim；promote 必须由人提供 claim 文本。

---

## 4. 文献树：章 → 节 → 段 → 句

```text
paper
  └── section_level1
        └── section_level2
              └── paragraph
                    └── sentence
```

稳定 ID：

```text
paper_id
section_id
para_id       = paper_id + section + sequence
sentence_id   = para_id + _sent_NNN
```

索引分工：

```text
paragraph vector     语义召回
sentence inverted    句级证据 / FTS
section              导航 / 引用 / 权限，不单独建向量
```

查询链：

```text
query
  -> paragraph vector recall
  -> sentence FTS
  -> rerank
  -> evidence: sentence_id + para_id + section_path
```

> 不把 section/paragraph/sentence 编号拼进 embedding 文本。
> embedding 前必须经过 `index_skip_reason`。

---

## 5. 单篇论文分析

`scipal-paper` 的设计目标：

```text
outline
  -> paragraph
  -> sentence
  -> evidence
  -> code links
  -> module map
  -> data flow
  -> replication plan
```

当前可用：

```text
GET /api/papers/<paper_id>/outline
GET /api/papers/<paper_id>/paragraphs
GET /api/papers/<paper_id>/paragraphs/first
GET /api/papers/<paper_id>/paragraphs/<para_id>/sentences
```

当前状态：

```text
reader service       PASS
HTTP routes          PASS（route/method）
outline 归一化       PASS（服务层）
scipal-paper MCP    18 tools（已加载）
```

---

## 6. 代码 RAG（CodeRAG）

```text
repo
  -> library_id
  -> snapshot / commit / ref
  -> file
  -> unit / function / class
  -> import / call / edge
```

检索层：

```text
BM25 + bm25_map       默认（ParadeDB）
Zoekt                 regex / symbol（文件级）
repo-map rerank       文件先验
embedding             辅助/实验
ES BM25               仅离线评测
```

当前能力：

```text
库列表 / 文件树 / 符号大纲
源码跳转
上下文包（target/imports/neighbors/token）
带证据回答（引用校验/无证据拒答）
版本元数据（ref/commit/package_version/environment）
查询日志 / 反馈 / bad case 导出 / gate
增量同步 / Zoekt 原子重建 / BM25 回滚 / 健康检查
```

版本元数据：

```text
pyproject / requirements / environment.yml
DESCRIPTION / renv.lock
nextflow.config
  -> code_rag.code_environments
  -> search/context/answer/UI 显示 version
```

边界：

```text
CodeRAG 目前不是代码执行平台
执行沙箱暂缓，等“生成可执行代码”阶段再上
```

公开评测：

```text
CoIR / CodeSearchNet-python
14,918 query
ES BM25 nDCG@10 0.7757
```

本地回归：

```text
200 cases
bm25      file@1 0.670
bm25_map  file@1 0.835
```

明确不宣称：

```text
1M 文件树低延迟
1M 文件树生产就绪
执行沙箱
```

详见：

```text
docs/architecture/CodeRAG-final-report.md
docs/architecture/CodeRAG-P0-execution-plan.md
docs/architecture/CodeRAG-capability-roadmap.md
```

## 7. 路由总览

`ARCHITECTURE.json` 是机器可读契约。当前校验：

```text
json_routes=<count>
app_routes=<count>
OK
```

主要路由组：

| 组 | endpoints | 作用 |
|---|---:|---|
| `rag_control` | 41 | RAG 控制面、plan、job、evidence、finalization、seal |
| `review_projects` | 26 | 系统综述、筛选、PRISMA、证据 |
| `papers_actions` | 35 | 本地 PDF、解析、附件、reader |
| `imports` | 8 | 导入会话 + 上传 + 队列 + 本地路径 |
| `protocols` | 14 | 实验协议 |
| `watch` | 14 | 文献监控 |
| `data` | 12 | 数据沙箱 / profile |
| `experiments` | 12 | 实验与运行 |
| `tenancy` | 9 | workspace / role |
| `claims` | 11 | claim cards / scope / formal gate |
| `hypotheses` | 7 | 假说/版本/候选/机制/证据 |
| `artifacts` | 7 | manifest / scope / promote / export / payload |
| `arbitration` | 3 | H5 ticket 列表 / 详情 / 人工作业 |
| `review_actions` | 9 | 综述动作 |
| `search` | 6 | 混合检索 |
| `ingest_tracking` | 6 | 入库跟踪 |
| `qa` | 5 | 问答 |
| `code_libraries` | 10 | 代码库/树/大纲/上下文/回答/反馈 |
| 其他 | 60 | auth、libraries、notes、tasks、references 等 |

完整路由：

```text
ARCHITECTURE.json
ARCHITECTURE.md
```

---

## 8. RAG 控制面

```mermaid
sequenceDiagram
    participant H as Human
    participant D as DSH
    participant C as Control Plane
    participant W as Worker
    H->>D: 目标
    D->>C: rag_plan
    C-->>H: plan_id / plan_hash
    H->>C: approve
    C->>W: dispatch
    W->>W: query / ingest / evaluate
    W-->>C: evidence / artifact
    C-->>H: review / finalize / seal
```

规则：

```text
DSH 提案
人批准
控制面执行
证据落 artifacts
```

封存：

```text
content_hash
Ed25519 signature
public key directory
RO-Crate / canonical.json
verify-seal
```

明确不做：

```text
外部 TSA
```

时间戳仍标注：

```text
timestamp_source = local_clock
```

---

## 9. 多租户与冻结

```text
当前：tenant-ready 单租户
平台冻结：T-001（Phase 2 E3–E8 frozen）
CodeRAG 冻结：C-001（绝对零跨库暂缓）
```

边界：

```text
一个 tenant + main
不做 tenant -> tenant
code-api 只读 core.libraries 做 workspace 校验
```

解冻条件与迁移：

```text
docs/architecture/Tenant-Freeze-Register.md
docs/architecture/CodeRAG-multitenancy-freeze.md
```

## 10. 快速开始

### Docker Compose

```bash
cp deploy/.env.example deploy/.env
# 设置 DSN、SCIPAL_SECRET_KEY、backup passphrase
docker compose -f deploy/docker-compose.yml up -d --build
curl http://127.0.0.1/api/health
```

### 本地开发

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python api_server.py
```

本地 app：

```text
http://127.0.0.1:5001
```

### 关键 DSN

```text
SCIPAL_CORE_DSN          -> scipal_core
SCIPAL_AUTH_DSN          -> scipal_core
SCIPAL_PG_DSN            -> scipal_core
SCIPAL_PG_CORPUS_DSN     -> scipal_rebuild（read）
SCIPAL_PG_MAIN_READ_DSN  -> scipal_rebuild（read）
SCIPAL_PG_OWNER_DSN      -> scipal_rebuild（write）
SCIPAL_PG_INGEST_DSN     -> scipal_rebuild（ingest）
```

本地启动时，所有 `host.docker.internal:5433` 要替换为 `127.0.0.1:5433`，否则会出现：

```text
198.18.1.238:5433 connection failed
```

---

## 11. 测试与校验

```bash
python -m unittest discover -s tests -p "test_*.py"
python scripts/validate_arch.py
python scripts/export_routes.py --check
python scripts/check_import_boundaries.py --strict
python scripts/audit_embedding_inputs.py --paper-id <id>
```

当前相关测试：

```text
1600+ tests（以 CI 为准）
```

架构：

```text
json_routes=<count>
app_routes=<count>
OK
```

---

## 12. 当前缺口

```text
R 深度 AST 未实现（v1 是保守扫描）
Rmd/Quarto chunk + 内部函数 v1
混合仓库 auto detect v1；跨语言低置信
HTML 尚未接入 corpus ingest
S8 本体对齐 DEFERRED
S9 自动循环仍是按需 collect / 未安装常驻 Scheduled Task
sentence evidence 链仍需按 claim 审计
Results/Methods 有启发式 fallback（body_headings）
app 重启后需再验证 outline 归一化
全库低质量 embedding 只修了 HCC 一篇

HITL / artifact：
  sign-off artifact、PDF/MD/DOCX/KB bundle、release approval 已跑通
  UI 尚未系统展示 scope badge / working watermark
  H5 只有事件流，没有独立仲裁工作台页面
  DOI 已发布，但批量 claim 覆盖仍未完成

CodeRAG：
  1M 文件树 P95 不合格（过滤后仍 1.2–4.2s）
  可执行代码生成未开始
  执行沙箱暂缓
  旧 snapshot 的环境元数据只有 ref fallback
```

---

## 13. 文档

| 文档 | 用途 |
|---|---|
| [设计-Paper-to-Code与主动科研工作流-v1](docs/设计-Paper-to-Code与主动科研工作流-v1.md) | 文献 → 代码 → 复刻总设计 |
| [设计-scipal-paper-单篇论文分析插件-v1](docs/设计-scipal-paper-单篇论文分析插件-v1.md) | 单篇论文插件设计 |
| [实验-Sentence-Tree](docs/实验-Sentence-Tree.md) | 句树入库 |
| [实验-Paper-Reader-API](docs/实验-Paper-Reader-API.md) | reader API |
| [实验-Embedding输入审计](docs/实验-Embedding输入审计.md) | 向量输入审计 |
| [实验-HTML解析器](docs/实验-HTML解析器.md) | HTML 解析 |
| [实验-Paper-Analysis](docs/实验-Paper-Analysis.md) | 单篇聚合入口 |
| [实验-Paper-Code-Links](docs/实验-Paper-Code-Links.md) | 论文代码链接 |
| [实验-Paper-Code-Bindings](docs/实验-Paper-Code-Bindings.md) | paper ↔ code library |
| [实验-Scipal-Paper-MCP](docs/实验-Scipal-Paper-MCP.md) | MCP 插件 |
| [CodeRAG 总结报告](docs/architecture/CodeRAG-final-report.md) | 检索/评测/边界 |
| [CodeRAG 代码实现](docs/architecture/CodeRAG-implementation-plan.md) | L6.1 proposal + 客户端 apply |
| [CodeRAG Sandbox](docs/architecture/CodeRAG-sandbox.md) | L7 Docker 隔离执行 |
| [系统健康报告](docs/architecture/System-Health-Report-2026-11-17.md) | D0–D4 问题/证据 |
| [开发模式 v2](docs/architecture/Development-Model-v2.md) | 团队版 Advanced |
| [Solo Lite](docs/architecture/Development-Model-Solo-Lite.md) | 单人 10–20 万行裁剪版 |
| [Solo Lite 执行手册](docs/architecture/Solo-Lite-Execution-Guide.md) | 每天照着做的步骤 |
| [生产代码预算](docs/architecture/Code-Budget-ADR.md) | 150k 上限/口径/门禁 |
| [插件契约](docs/architecture/Plugin-Contract.md) | manifest/生命周期/卸载 |
| [插件作者指南](docs/architecture/Plugin-Authoring.md) | 脚手架/边界/测试 |
| [引用完整性插件](docs/architecture/Citation-Integrity-Plugin.md) | DOI/PMID/撤稿核验 |
| [SciNet-lite Pilot](docs/architecture/SciNet-Lite-Pilot.md) | citation context 抽取 |
| [关系感知检索 ADR](docs/architecture/Relation-Aware-Retrieval-ADR.md) | RRF/链接预测/不做情感 accuracy |
| [检索 Trace](docs/architecture/Retrieval-Trace.md) | P1 旁路 trace / 配置 hash |
| [配置优化评估](docs/architecture/Retrieval-Config-Optimization-Evaluation.md) | LLM vs BO，DEFERRED |
| [检索失败分类](docs/architecture/Retrieval-Failure-Taxonomy.md) | S1 held-out 人工标注 |
| [检索研究计划表](docs/architecture/Retrieval-Research-Decision-Plan.md) | 决策/冻结/下一步 |
| [审计优先检索](docs/architecture/Audit-First-Retrieval.md) | Audit Record v1 / 硬约束 |
| [审计复核回路](docs/architecture/Audit-Review-Plan.md) | 证据账本 / BO 减少复核量 |
| [证据账本 Schema](docs/architecture/Evidence-Ledger-Schema.md) | claim/evidence/priority v1 |
| [账本决策表](docs/architecture/Evidence-Ledger-Decisions.md) | unit_role / AnswerVersion / chain / outbox |
| [证据约束重写](docs/architecture/Evidence-Rewrite.md) | 只允许选中证据 |
| [审计指标](docs/architecture/Audit-Metrics.md) | yield / burden / closure |
| [预印本就绪清单](docs/architecture/Preprint-Readiness.md) | 可复现/可验证/可引用 |
| [代码审查](docs/architecture/Code-Review-2026-11-18.md) | 审计/outbox/重写风险 |
| [路由与数据流](docs/architecture/Routing-and-Data-Flow.md) | 人机位置/润色/审计 |
| [Artifact 说明](docs/papers/Artifact-Release.md) | 版本/复现/样例 |
| [BO Lab 插件](docs/architecture/Bayes-Lab-Plugin.md) | GP-UCB，默认关闭 |
| [P2 论文底稿](docs/papers/P2-Audit-First-Retrieval.md) | audit-first RQ/证据边界 |
| [P1 论文底稿](docs/papers/P1-Platform-MCP-SDK.md) | 双层 MCP/SDK/审计 |
| [负结果索引](docs/papers/Negative-Results-Index.md) | 失败实验记录 |
| [AI 开发三阶段](docs/architecture/AI-Assisted-Development-Stages.md) | vibe/计划/工业化 |
| [CodeRAG 能力路线](docs/architecture/CodeRAG-capability-roadmap.md) | L0–L8/沙箱冻结 |
| [实验-Replication-Plan](docs/实验-Replication-Plan.md) | 复刻计划 |
| [实验-证据质量修复](docs/实验-证据质量修复.md) | caption/首段/句内图注 |
| [实验-全库Caption审计](docs/实验-全库Caption审计.md) | 全库 caption 审计 |
| [实验-Results-Fallback](docs/实验-Results-Fallback.md) | Results 标题回退 |
| [实验-Section-Types](docs/实验-Section-Types.md) | outline section_type |
| [实验-Section-Type-覆盖](docs/实验-Section-Type-覆盖.md) | 覆盖率审计 |
| [实验-Paper-Sources](docs/实验-Paper-Sources.md) | 来源层 |
| [实验-JATS-Native](docs/实验-JATS-Native.md) | JATS 原生层 |
| [实验-HTML-Native](docs/实验-HTML-Native.md) | HTML 原生层 |
| [实验-PDF-Native](docs/实验-PDF-Native.md) | PDF 原生层 |
| [实验-Federation](docs/实验-Federation.md) | 论文联邦视图 |
| [讨论-租户独立建库与插件化导入管线](docs/讨论-租户独立建库与插件化导入管线.md) | 租户建库讨论 |
| [讨论-04-CodeRAG是否按语言建库](docs/讨论-04-CodeRAG是否按语言建库.md) | CodeRAG 分库边界 |
| [讨论-05-文献监控与自动入库](docs/讨论-05-文献监控与自动入库.md) | 监控触发入库 |
| [讨论-06-租户工作区隔离与星形联邦](docs/讨论-06-租户工作区隔离与星形联邦.md) | 租户隔离与联邦拓扑 |
| [租户联邦执行计划总表](docs/plans/tenant-federation/00-execution-plan.md) | E0–E8 执行状态 |
| [决策-单租户优先](docs/plans/tenant-federation/DECISION-single-tenant-first.md) | 暂停 E3–E8 |
| [架构-租户状态与Phase2Roadmap](docs/架构-租户状态与Phase2Roadmap.md) | 当前架构状态 |
| [单租户交付执行计划总表](docs/plans/single-tenant/00-execution-plan.md) | N0–N3 交付计划 |
| [N0 单租户导入管线](docs/plans/single-tenant/N0-import-pipeline.md) | 导入管线计划 |
| [方案-HTML-first 批量入库](docs/plans/single-tenant/H-html-batch.md) | H0–H4 方案 |
| [H0 HTML Batch CLI](docs/plans/single-tenant/H0-html-batch.md) | 批量 CLI 计划 |
| [H1 Nature/PMC Adapter](docs/plans/single-tenant/H1-nature-pmc-adapter.md) | HTML 适配器 |
| [H2 HTML 质量门禁](docs/plans/single-tenant/H2-html-quality-gate.md) | 质量门禁 |
| [H3 PDF fallback](docs/plans/single-tenant/H3-pdf-fallback.md) | PDF 回退 |
| [H4 Cell/JS adapter](docs/plans/single-tenant/H4-cell-js-adapter.md) | Cell 访问层 |
| [U0 前端批量上传](docs/plans/single-tenant/U0-upload-staging.md) | 上传 staging |
| [U1 Import Queue](docs/plans/single-tenant/U1-import-queue.md) | DB 队列 + worker |
| [U2 DSH 本地路径](docs/plans/single-tenant/U2-dsh-local-import.md) | DSH 路径导入 |
| [实验-HTML批量验收](docs/实验-HTML批量验收.md) | 综合验收 |
| [实验-N0-端到端](docs/实验-N0-端到端.md) | N0 端到端 |
| [N1 审查发布](docs/plans/single-tenant/N1-review-publish.md) | Review/Publish 门禁 |
| [实验-N1-审查发布](docs/实验-N1-审查发布.md) | N1 验收 |
| [N2 Watch 自动入库](docs/plans/single-tenant/N2-watch-auto-ingest.md) | Watch 并入 ImportSession |
| [实验-N2-Watch](docs/实验-N2-watch.md) | N2 验收 |
| [N3 薄插件层](docs/plans/single-tenant/N3-thin-adapters.md) | Parser/Review/Sink |
| [实验-N3-适配器](docs/实验-N3-适配器.md) | N3 验收 |
| [A+B 方案](docs/plans/single-tenant/AB-annotations-citations.md) | 标注 + 引用网络 |
| [A 标注层](docs/plans/single-tenant/A-annotations.md) | 标注计划 |
| [B 引用网络](docs/plans/single-tenant/B-citations.md) | 引用计划 |
| [审计-功能实现盘点](docs/审计-功能实现盘点.md) | A/B 前盘点 |
| [实验-A-标注](docs/实验-A-标注.md) | A 验收 |
| [实验-B-引用网络](docs/实验-B-引用网络.md) | B 验收 |
| [审计-A-B-收口](docs/审计-A-B-收口.md) | A+B 收口 |
| [实验-后续1-5](docs/实验-后续1-5.md) | 补库/空态/前端/no-op |
| [实验-后续6-worker-pdf](docs/实验-后续6-worker-pdf.md) | worker/PDF fast path |
| [S1 召回基线](docs/plans/search/S1-recall-baseline.md) | 召回评测方案 |
| [manuscript-polish skill](skills/manuscript-polish/SKILL.md) | 润色 skill v1 |
| [D 在线双轨](docs/plans/search/D-online-dual-track.md) | 在线命中自动本地化 |
| [实验-D0-双轨拆分](docs/实验-D0-双轨拆分.md) | D0 验收 |
| [实验-D1-候选表](docs/实验-D1-候选表.md) | D1 验收 |
| [实验-D2-格式解析](docs/实验-D2-格式解析.md) | D2 验收 |
| [实验-D3-自动入库](docs/实验-D3-自动入库.md) | D3 验收 |
| [实验-D4-abstract升级](docs/实验-D4-abstract升级.md) | D4 验收 |
| [实验-D5-双轨展示](docs/实验-D5-双轨展示.md) | D5 验收 |
| [审计-D-双轨收口](docs/审计-D-双轨收口.md) | D 收口 |
| [实验-Paper-Section-API](docs/实验-Paper-Section-API.md) | 按类型取整节 |
| [实验-R-Parser-v1](docs/实验-R-Parser-v1.md) | R 解析与 ingest |
| [实验-Paper-Module-Map](docs/实验-Paper-Module-Map.md) | 模块视图 |
| [实验-Paper-Data-Flow](docs/实验-Paper-Data-Flow.md) | 数据流 |
| [实验-第二篇论文-端到端](docs/实验-第二篇论文-端到端.md) | 第二篇论文验证 |
| [实验-Paper-Plugin-Smoke](docs/实验-Paper-Plugin-Smoke.md) | 插件 smoke |
| [实验-Rmd-Mixed](docs/实验-Rmd-Mixed.md) | Rmd/混合仓库 |
| [实验-Cross-Language-Edges](docs/实验-Cross-Language-Edges.md) | 跨语言低置信边 |
| [v0.1.5 release notes](docs/releases/v0.1.5.md) | 热修复：tenant claims schema |
| [v0.1.4 release notes](docs/releases/v0.1.4.md) | 假说工作台 / evidence / DSH 锁定 |
| [Changelog](CHANGELOG.md) | 面向用户的版本变更 |
| [HITL retention](docs/ops/hitl-retention.md) | decision 历史 / 保留矩阵 / dispute |
| [Sandbox provenance](docs/ops/sandbox-provenance.md) | image/proposal/artifact/source 的 hash 链 |
| [Test database isolation](docs/ops/test-database.md) | 禁止用生产 DSN 跑全量测试 |
| [Artifact output storage](docs/architecture/Artifact-Output-Storage.md) | manifest / ephemeral / private / classified |
| [HITL architecture v1](docs/architecture/HITL-Architecture-v1.md) | 判断权 / 状态迁移 / HITL 双回路 |
| [Guard policy](docs/architecture/Guard-Policy.md) | 词表来源 / 版本 / 分层 / 审批状态 |
| [Hypothesis versioning](docs/architecture/Hypothesis-Versioning.md) | append-only versions / based_on_version |
| [Working vs formal scope](docs/architecture/Working-Formal-Scope.md) | working 禁止 accepted / formal gate |
| [H5 arbitration workbench](docs/architecture/H5-Arbitration-Workbench.md) | ticket 列表 / 详情 / 人工作业 |
| [Hypothesis evidence export](docs/architecture/Hypothesis-Evidence-Export.md) | excluded 披露 / artifact payload |
| [Artifact Center](docs/architecture/Artifact-Center.md) | artifact 列表 / publication gate / payload |
| [Review draft evidence](docs/architecture/Review-Draft-Workbench.md) | 句子级证据下钻 |
| [Project workbench](docs/architecture/Project-Workbench.md) | project / experiment / run / workspace 关联 |
| [Home workbench](docs/architecture/Home-Workbench.md) | 首页 Claims/H5/Artifact/Review 计数 |
| [Scripts boundary](docs/architecture/Scripts-Boundary.md) | app 不 import scripts；脚本 SQLite 显式登记 |
| [Claim sign-off](docs/architecture/Claim-Signoff.md) | formal claim 的独立 sign-off artifact |
| [Claim evidence audit](docs/architecture/Claim-Evidence-Audit.md) | sentence evidence 的 anchor/strength/重复审计 |
| [Stock module precheck](docs/architecture/Stock-Module-Precheck.md) | 存量+测试模块禁止全量覆盖 |
| [Change size precheck](docs/architecture/Change-Size-Precheck.md) | PRE-002 300/500 行分级门禁 |
| [SDD pipeline falsify](docs/sdd/SDD-Pipeline-Falsify.md) | SDD 治理管线可信性自检 |
| [Artifact payload store](docs/ops/artifact-store.md) | 独立 scipal_artifacts 库 / DSN / smoke |
| [开发-模块手册](docs/开发-模块手册.md) | 模块职责 / 路由 / 二次开发 |
| `scipal-artifact` MCP | manifest 查询 / scope / promote / export |
| [Schema parity guard](docs/ops/schema-parity.md) | public / tenant claims schema 漂移检查 |
| [DSH version lock](docs/ops/DSH-version-lock.md) | DSH 版本锁定 / 升级 gate / 回滚 |
| [S7 单用户假说工作台](docs/plans/subsystems/S7-S8-single-user-seams.md) | 假说/候选/claim/评估边界 |
| [S9 hypothesis collect](docs/plans/subsystems/S9-hypothesis-collect.md) | durable worker 的假说候选搜集任务 |
| [S9 hypothesis watch](docs/plans/subsystems/S9-hypothesis-watch.md) | 定时排程 active hypothesis 的 collect task |
| [架构说明](ARCHITECTURE.md) | 运行时 / 数据边界 / HITL / artifact |
| [开发流程规范](docs/开发流程规范.md) | SDD / 审批 / 生成物 / 合并门 |
| [工程治理门禁规范](docs/工程治理门禁规范.md) | contract lock / physical moat / Rule 11–13 |
| [Architecture JSON](ARCHITECTURE.json) | 机器可读路由契约 |
| [Documentation index](docs/README.md) | 全部文档 |

---

## 14. 仓库结构

```text
api_server.py          Flask 入口
routes/                路由 blueprints
services/              search / papers / rag_control / review / claims / artifacts / hypothesis / scheduler
mcp_server/            scipal-* MCP stdio servers
packages/dsh-scipal/   DSH bridge contract / cordis patch
build_db/              parser / JATS / PG writer
frontend/              HTML/CSS/JS
docs/                  设计、实验、迁移、操作
scripts/               smoke / audit / validate / backfill
tests/                 unittest
deploy/                Docker / compose / migration SQL
ARCHITECTURE.json      路由契约
```

---

## 15. 一句话

```text
论文不是一段文本
而是一棵可引用的树
代码不是一个 repo
而是一组可定位的模块
```

SciPal 的工作是：

```text
把树建好
把证据留住
把代码定位准
把 working 和 formal 分开
把最终判断留给人
```
