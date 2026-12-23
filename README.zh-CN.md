# SciPal — 人在回路的科研智能体工作台

> **状态：架构已稳定；Personal Edition baseline 已于 2026-12-18 打 tag；DSH 是可选外部 agent runtime，主要服务 SciPal 自身维护/开发；BioAgent 代码能力默认走本地 provider；后续主要通过 Agent 插件增加功能。**
> SciPal 是可本地部署的科研工作台：文献/代码 RAG、Claims 与证据、综述与 artifact、
> 独立仲裁回路、Harness 试验台。不是临床或受监管决策系统。
>
> 定位说明：[科研证据、执行与治理基座](docs/architecture/SciPal-Positioning.md) — SciPal 是治理优先，不是模型优先的 agent 框架。

**简体中文** | [English](README.md)

## Hero Case：看起来合法，不等于真的能工作

一个 agent 给 `src/mathmod.py` 加 docstring 时，交出了结构合法但会重写整个文件的
proposal，悄悄删掉了已有的 `sub()` 函数。SciPal 在真实 sandbox 中运行测试并捕获：

```text
AttributeError: module 'mathmod' has no attribute 'sub'
```

保留 `sub()` 后，同样的测试通过。SciPal 的卖点不是“agent 更聪明”，而是
agent 的科研行为可以被检查、记录、审阅，然后再决定是否接受。

- [Hero Case 报告](docs/ops/Code-Workbench-Hero-Case-2026-12-23.md)
- [演示稿](docs/ops/Code-Workbench-Hero-Case-Demo-Script.md)
- [真实数据验证](docs/ops/Scanpy-PBMC3K-Case-2026-12-23.md)
- [隐藏关键参数案例](docs/ops/Code-Workbench-Parameter-Case-2026-12-23.md)
- 浏览器页面：`/hero-case.html`
- 复现：`python scripts/run_code_workbench_hero_case.py`
- 一条命令 demo：`python scripts/run_hero_case_demo.py`
- 文献流程：`python scripts/run_literature_end_to_end.py`

## 功能图（非软件工程视角）

![SciPal 功能图](docs/architecture/assets/scipal-functional-map-zh.png)

> 如果你不是软件工程师，先看这张图。你提出目标和确认关键步骤；SciPal 帮你找证据、组织工作、记录审计并产出可追溯结果。工具和外部 Agent 只帮忙，不替你拍板。

### 详细功能模块与工作流

![SciPal 功能模块与工作流](docs/architecture/assets/scipal-functional-detailed-zh.png)

> 逐模块交接：研究入口、知识检索、证据组织、人工确认、代码能力、生物实验执行、结果与产物、复核结论。回归试验台、审计治理、可选 Agent/DSH 是支撑能力，不改变审批权。详见 [功能图说明](docs/architecture/Functional-Map.md)。

## 架构总览

![SciPal 人在回路详细架构](docs/architecture/assets/scipal-detailed-architecture.png)

> 详细视图：人的判断、浏览器/Web UI、可选外部 DSH agent runtime（经 MCP/HTTP）、可选 DSH ACP code-authoring provider、SciPal 领域服务与控制面、独立仲裁、代码能力、Harness、数据边界与执行回路。

![SciPal 五 Lane 当前架构](docs/architecture/assets/scipal-five-lane-architecture.png)

> 五 Lane：**Human / 交互与可选 agent runtime / Domain / Data / Execution**。H1–H5 归人；DSH 是可选外部 agent runtime，不裁决；SciPal 自有 runtime orchestrator/worker 不依赖 DSH；scope gate 与 HITL 状态机显式存在。


## Bio 平台架构

![Bio 平台架构总览](docs/architecture/assets/bio-platform-overview.svg)

> 总览：工具知识、独立 RAG 实例、执行、验证与审计平面。可选外部 agent runtime 可经 MCP/HTTP 检查、提交与提议，但不能批准。

![Bio 平台详细架构](docs/architecture/assets/bio-platform-detailed.svg)

> 详细视图：ToolContract 生命周期、分域 RAG、签名 site 执行、L3 promotion、incident/repair 与审计溯源；外部 agent runtime 不属于审批权威链。

Bio 平台复用既有 SciPal 控制面、证据协议与审计边界，但不把工具文档与论文混合，也不把外部 CADD/WES/GWAS 或真实 HPC 验证冒充为已完成。DSH 是可选外部 agent runtime，不是 Bio 平台的 runtime 依赖。详见 [Bio-Platform-Architecture.md](docs/architecture/Bio-Platform-Architecture.md)。

## Personal Edition baseline

![SciPal Personal baseline 架构](docs/architecture/assets/personal-baseline-architecture.svg)

> Personal Owner / Maintainer 工作台：PostgreSQL-only 运行时、ModelGateway、插件 manifest/model binding、HITL self-approval、审计、备份恢复、code index freshness 和 Personal Runbook。DSH 是可选外部 agent runtime，不是 runtime 依赖。

```text
baseline tag: personal-baseline-2026-12-18
target: 7fcb834e
release note: docs/releases/Personal-Baseline-2026-12-18.md
```

**实际交付状态**（详见 [completion review](docs/audits/Personal-Baseline-Completion-Review.md)）：

```text
已接入并验证：
  配置/bootstrap/doctor、插件 manifest registry、ModelGateway 调用点、
  插件 model_binding -> claim-verifier-nli 真实 adapter、
  ModelGateway raw identifier 字段 guard + chat_record 脱敏路径、
  配置 pseudonym key 后 ModelGateway 自动文本 pseudonymization、
  ModelGateway known-ID 精确 pseudonymization（JSON 列表）、
  code_health 消费 code_revalidations freshness、
  plugin_run worker 路径中的 PluginRunner audit_sink、
  plugin_dag worker 路径中的 Orchestrator、
  agent_loop worker 路径中的 BoundedAgentLoop、
  DurableAsyncResultInbox + agent_async/agent_async_result 路径、
  reference_clustering async producer 桥、
  通用 agent producer registry、
  `bio_fixture` 非 reference Agent adapter（synthetic FixtureBioRunner）、
  `scanpy_step` 非 reference Agent adapter（固定步骤；需 SCIPAL_SCANPY_PYTHON）、
  `scanpy_workflow` 非 reference Agent adapter（PBMC3K contract；显式 approved_nodes）、
  `sequence_qc` 非 reference Agent adapter（FASTA/FASTQ QC，root-scoped）、
  `bed_stats` 非 reference Agent adapter（BED interval QC，root-scoped）、
  真实 Scanpy workflow smoke（synthetic h5ad，scanpy 1.12.6）、
  真实 PBMC3K dataset workflow smoke（2700 × 32738）、
  持久化 BioRun/BioStep registry smoke（9 steps/9 checkpoints/1 event）、
  真实 PBMC3K 经持久化 registry（9 steps/9 checkpoints/1 event）、
  真实 PBMC3K + 持久化 review_after gate 审批（3 条 review）、
  持久化 approve_before gate smoke、
  持久化 Scanpy worker 端到端（队列 + 3 gates + completed）、
  Scanpy worker daemon 启动/安装脚本、
  BioCode capability contract + 本地 CodeRAG code-authoring provider（仅提案）、
  code-implementation execution 需要显式 human action token + approve=true、
  CodeProposal -> CodeWorkspace 未测试候选派生、
  签名 sandbox 结果 attestation 回写候选 derivation 测试状态、
  直接创建 derivation 只接受 test_status=not_run、
  ToolRelease 创建需要 human action + derivation 测试证据、
  ToolRelease 草稿创建会冻结已审查的 derivation、
  从 Python/Nextflow proposal 抽取 effective parameters；隐藏 critical 常量会被标记、
  R/shell/YAML/Snakemake effective parameter 抽取、
  可选 DSH ACP v1 stdio code-authoring provider（显式配置，不是 runtime 依赖）、
  BioAgent 代码能力默认走 SciPal 本地 provider；DSH 是可选项，主要服务 SciPal 自身维护/开发、
  code implement 路由默认使用本地 provider，不依赖 DSH、
  bio_code_author worker 任务在 scheduler worker 内运行本地 provider、
  bio_code_author 可选地创建 CodeWorkspace candidate derivation、
  CodeProposal 携带 effective parameters、critical parameters 与 hidden critical 标记、
  code capability golden tasks（参数与 proposal 契约）、
  CodeAuthor propose_tests 能力与 test 文件校验、
  审计事件 v2 schema/versioning 与代码能力事件覆盖、
  对象绑定的人工 approval 记录、五态 gate 结果、derivation freeze 审批、
  发布审批/gate 强制检查、approval HTTP 签发路由、审计报告/UI 可见性、
  参数 digest、stale 检查、运行入口 stale 阻断与运行参数 override stale 规则、
  code proposal 与 bio_code_author worker 审计事件、
  stale_warning 审计事件、
  code capability 审计覆盖 gate profile、
  runtime governance 审计覆盖 gate profile、
  runtime 覆盖包含 approval 撤销与 memory 过期、
  runtime 覆盖包含完整 approval 生命周期事件、
  code / environment / evidence digest stale 链、
  参数事实 origin / confidence / evidence / unresolved 来源信息、
  参数事实 nullable / return_type / unresolved_reason、
  文档 / PDF / LLM 的 inferred 参数事实、
  真实 PDF 文件读取 inferred 参数事实、
  参数级 memory 的 PostgreSQL E2E 审计序列、
  参数级 memory 显式过期审计事件、
  approval 撤销审计事件、
 PostgreSQL E2E 覆盖 approval 撤销、
 LLM 参数事实以 inferred 进入代码提案、
 可选外部 approval 信任根签名、
 approval trust-root 密钥轮换、
 approval trust-root 密钥文件支持、
 代码能力 E2E 覆盖 approval 信任根、
  审计报告 UI 展示 approval scope 与 run/checkpoint 关联、
  审计报告 UI 显示 approval 签名状态、
  审计报告 UI 校验 approval 签名状态、
  审计报告 UI 展示 approval 实际过期状态、
  审计报告 UI 展示 BioRun 参数过期状态与 memory hint 数量、
  审计报告 UI 展开 BioRun memory hint 明细、
  审计报告 UI 展示参数 memory 原因与到期时间、
  Audit Chain v2 实现状态记录在 design doc、
  approval 撤销 HTTP 路由与审计页操作、
  审计页撤销操作支持填写原因、
  审计报告展示 approval 撤销原因、
  过期 approval 被使用时写入 human.approval.expired 事件、
  approval 过期扫描与 CLI、
  parameter memory hint 过滤/排序与过期扫描、
  approval 使用校验失败时写入 human.approval.denied 事件、
  Code Workbench 提案 UI 展示参数来源信息、
  Code Workbench 显示 nullable / return_type / unresolved_reason、
  未解决 critical 参数的 freeze gate、
  持久化五态 gate 结果与 gate_evaluated 审计事件、
  代码 freeze 与工具发布 gate 的 Personal self-approval allowlist、
  PostgreSQL 代码能力 E2E 审计序列测试、
  approval scope 强制执行、
  参数级工具结果 memory、
  参数 memory 审计报告/UI 可见性、
 BioRun 完成时写入参数级 memory、
 BioRun 规划时携带参数 memory hints、
  BioStep checkpoint 与人工审批审计事件、
  基于 workflow contract 的 ActionUnit adapter（contract hash 版本）、
  ActionUnit 长期复用 workflow contract（决策记录）、
  审计报告筛选/分页与 CSV/JSON 导出、
  审计报告 recent 查询使用 materialized CTE 与索引、
  README/架构文档计数自动校验、
  治理例外结构与 PR 顺序自动校验、
  代码预算基线记录与 strict 门禁、
  PackageProfile v0 不依赖 LLM 提取 Python/R/Nextflow 包级事实、
  PackageGraph v0 支持 callers/callees/tests/public API 与 snapshot 证据、
  Code Intelligence 工具网关与受限上下文合成器、
  RefactorPlan v0 支持 split/move/rename/delete、shim 与测试影响、
  Compatibility Gate v0 支持 API diff、测试、golden output 与晋升判定、
  多语言 sandbox runner：Python / R / Nextflow、
  BioCodeRules v0 规则与 RefactorPlan 规则门禁、
  Package Workbench UI 展示包图谱、计划、兼容性与审批预览、
  基于 Code Intelligence 工具的模型无关 CodeAuthoringProvider adapter、
  Code Intelligence 审计事件：分析/图查询/计划/门禁/决定、
  Code Intelligence benchmark：包理解/拆包/API 升级 golden tasks、
  基于内容指纹的解析/图谱/上下文缓存与 snapshot 失效、
  Archify Code Analysis pilot：边界配置、baseline 与 parity adapter、
  可选的 Archify 本地 CI 与审计事件接入、
  只读 architecture_diagnostics 工具：snapshot artifact 与有界 findings、
  BioCode 架构诊断能力位与 provider evidence 传递、
  bio_code_author worker 显式 snapshot 诊断 artifact 接入、
  可选 live Archify 诊断 provider（SCIPAL_ARCHIFY_LIVE 开关）、
  bio_code_author 创建 candidate 前的强制 CodeProposalGate、
  worker gate 输入：package profile、C4 兼容性与测试结果、
  candidate 创建前的 code.proposal_gate.evaluated 审计事件、
  gate 中 sandbox 测试签名 attestation 与 proposal digest 校验、
  已验签测试 attestation 写入 candidate derivation、
  人工批准的 sandbox 执行：签名测试结果进入 gate、
  attestation 与 policy snapshot 的 canonical JSON digest、
  Package Workbench 展示 CodeProposalGate 证据与 Archify 诊断、
  CLI bundle builder：从真实包根生成 Package Workbench bundle、
  Package Workbench 决定 JSON 写入 code.review.decided 的 CLI bridge、
  Package Workbench 支持同源 bundle URL 加载、
  workbench 决定与 bundle 内容的 bundle_digest 绑定、
  PyWebView 桌面壳 POC：每次运行生成本地 desktop token、
  桌面壳可从 web/dist 加载已构建 Vue SPA 并支持 SPA fallback、
  桌面壳 remote backend 模式与 headless --serve sidecar 模式、
  生产代码预算排除 frontend/ 与 web/、
  Package Workbench 面板已进入 Vue 的 /bio/code 页面、
  桌面壳为桌面 session 解析本地 tenancy owner、
  PyInstaller 桌面打包 POC 命令（dry-run 与 bundle 输入）、
  PyInstaller 桌面 POC 构建已验证；因捆绑 ML 栈产物较重、
  轻量远程 PyInstaller 客户端已验证，约 35 MB、
  远程客户端首次连接 URL 配置、版本号和约 17 MB 发布 zip、
  桌面壳默认加载已构建 Vue SPA，并支持 --legacy 回退、
  前端 Playwright 审计页/工作台回归、
  DSH ACP 传输 smoke（initialize/session/prompt 已到达；模型鉴权缺失）、
  worker install HKCU Run fallback smoke、
  worker install schtasks.exe fallback 尝试、
  PostgreSQL 16 restore drill（Docker，摘要校验通过）、
  100k 行/表 PostgreSQL restore 规模演练、
  两个独立目标库并发 PostgreSQL restore 演练（50k 行/表）、
  1M 行/表 PostgreSQL restore 演练、
  定时 code revalidation 桥、
  task/correlation/effect/operation/retry 控制、HITL 标记 + decision 审计、
  Personal UI、runbook、可复现 tag。

已实现为模块/协议 + 离线测试，但未完全接入每条生产路径：
  DSH ACP 模型执行（DEEPSEEK_API_KEY）/ 当前环境 Task Scheduler 实际验证 / 更广生信 Agent、正则/known-ID 自由文本 identifier 识别、
  完整生产数据集 restore 耗时、BoundedAgentLoop 生产 worker 接线。
```

这个 tag 是可复现的 **协议/模块 baseline**，不是“所有运行时路径都已端到端接线”的声明。

---

## 1. SciPal 是什么

SciPal 不是单一聊天机器人，也不是把主系统改造成 Harness。它是**工作台 + 独立控制面**：

```text
人
  ├─ 浏览器 / Web UI ──────────────┐
  └─ 可选外部 DSH runtime ─────────┤
       （MCP/HTTP；可选 ACP）        │
                                    ▼
                          SciPal API / MCP gateway
                                    └─ SciPal 工作台
                                         ├─ 文献 RAG / 代码 RAG
                                         ├─ Bio 平台
                                         │    ├─ ToolContract / ToolRelease
                                         │    ├─ tool_docs / literature RAG 实例
                                         │    ├─ validation / promotion
                                         │    └─ 执行 / incident 审计
                                         ├─ Claims / Evidence
                                         ├─ Review / Artifacts
                                         ├─ 独立仲裁
                                         ├─ Harness 试验台
                                         └─ Agent 插件
```

DSH 边界更新（2026-12-18）：

```text
DSH 是可选的 external agent runtime 与维护工具。
它可以运行 agent session、tools/skills、workflow、subagent 和定时维护任务，
但只能通过 MCP/HTTP 访问 SciPal。
SciPal 自有 runtime orchestrator 与 worker 不依赖 DSH。
DSH 不拥有 SciPal 证据、审批、审计或直接数据库写入权。
```

核心规则：

```text
人负责目标、审批、取舍
Agent 负责执行
SciPal 负责证据、账本、审计、状态
仲裁负责冲突判断，且不依赖任何 Agent
```

---

## 2. 当前架构

| 层 | 职责 | 关键模块 |
|---|---|---|
| 交互 | 人机界面与编排 | `frontend/`、`routes/` |
| 协议 | MCP 边界 | `mcp_server/` |
| 外部 Agent runtime | 可选 DSH 或其他 MCP/HTTP client；编排、工具、定时维护 | 外部 DSH；`mcp_server/` |
| 工作台 | 科研交互 | `services/search/`、`services/review/` |
| 证据 | Claims 与溯源 | `claims` schema、`services/claims/` |
| 发布 | Artifact 与 rendition | `publication` schema、`services/artifacts/` |
| 仲裁 | 冲突 case 与 decision | `arbitration` schema、`services/arbitration/` |
| Harness | trial、snapshot、assertion、trace | `harness` schema、`services/harness/` |
| Bio 平台 | ToolContract、RAG 实例、validation、执行、incident | `services/runtime/`、`services/rag_engine/`、`services/experiments/` |
| Agent | 插件契约与注册 | `services/agents/` |
| 平台 | 审计、outbox、auth、tenancy | `services/governance/`、`services/db/` |
| 数据 | PostgreSQL 16 + pgvector | `deploy/sql/` |

runtime 主路径是 `浏览器 / Web UI -> SciPal API`；MCP 是可选外部边界。
DSH 不是 runtime 依赖，SciPal worker、Bio run、review 与 audit 都不需要它。

Schema：

```text
claims
publication
arbitration
harness
public
auth
lib_ws_default
```

---

## 3. 独立仲裁

仲裁是一等公民，不是某个 RAG Agent 的功能。

```text
Agent / Claim
  -> 规范化 EvidencePosition
  -> ArbitrationCase
  -> ArbitrationDecision
  -> 可选 ArbitrationFeedback
```

保证：

```text
仲裁核心不 import claims / review / agents
Agent 不直接写 arbitration 表
legacy claim ticket 写入已由代码 + DB trigger 停用
正式决策仍需人工批准
```

详见 [Arbitration-Independence.md](docs/architecture/Arbitration-Independence.md)。

---

## 4. Agent 插件模型

新增 Agent 不需要修改仲裁核心。

```text
AgentManifest
  身份、schema、引擎、执行适配器、
  可调参数、仲裁策略

AgentResult
  subject、actual、evidence_refs、artifacts、metrics、trace

ArbitrationIntake
  校验并翻译成 ArbitrationCase
```

契约设计：[Agent-Contracts-Design.md](docs/architecture/Agent-Contracts-Design.md)。

当前 reference vertical：

```text
reference_clustering
  resolution=0.8 -> clusters=4
  -> 仲裁 case
  -> feedback resolution=1.0
  -> rerun -> clusters=5
```

这是 reference vertical，不是生产级生信 Agent。

---

## 5. Harness

Harness 是受控试验台，不是整个系统。

```text
Harness
  ├─ TrialService
  ├─ SnapshotStore
  ├─ AssertionEvaluator
  ├─ TraceStore
  ├─ TrialRunner（local）
  └─ MCP gateway（8 tools / 4 resource templates）
```

用途：

```text
Agent 回归
fixture 驱动评测
trace 捕获
replay / compare
DSH 侧调试
```

边界：[Harness-Boundary-and-MCP-Contract.md](docs/architecture/Harness-Boundary-and-MCP-Contract.md)。

---

## 6. 治理

开发由确定性门禁约束，而不是模型自审。

```text
SDD 契约
capability manifest（18 条）
capability search / reuse 声明
schema ownership guard
exact contract duplicate guard
drift guard
migration lock
300 行预警 / 500 行拦截
stock module 200 行高风险
人工合并批准
```

详见：

- [开发流程规范](docs/开发流程规范.md)
- [工程治理门禁规范](docs/工程治理门禁规范.md)
- [开发-模块手册](docs/开发-模块手册.md)

---

## 7. 仓库地图

```text
api_server_factory.py     Flask app factory
routes/                   HTTP endpoints
services/                 领域服务
  search/ review/ claims/ artifacts/
  arbitration/ harness/ agents/
mcp_server/               MCP servers
plugins/                  运行时插件与 adapter
frontend/                 Web UI
deploy/sql/               migrations 001–134 + base schemas
tests/                    单元/集成测试
scripts/                  guards、导出、runner
docs/architecture/        架构决策
docs/capabilities/        capability manifest
```

当前规模（2026-12-20）：

```text
456 endpoint paths
470 route+method
42 blueprint groups
147 locked migrations
18 capability entries
2961 unit/integration tests (70 skipped)
```

---

## 8. 快速开始

```bash
# Python 环境
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# PostgreSQL 16 + pgvector
python scripts/migration_status.py --check

# Personal 配置 / doctor / smoke
python scripts/config_template.py --check
python scripts/bootstrap_personal.py --init
python scripts/bootstrap_personal.py --doctor
python scripts/bootstrap_personal.py --smoke

# Web
python api_server_factory.py

# Harness MCP（stdio）
python mcp_server/harness_server.py
```

Personal 运维：[Personal Runbook](docs/ops/Personal-Runbook.md)。
部署与恢复：[RUNBOOK.md](docs/RUNBOOK.md)。

---

## 9. 状态与边界

已实现：

```text
文献/代码 RAG
Claims 与证据
Review 与 Artifacts
独立仲裁
Harness H1–H4
AgentManifest / AgentResult / Intake / Feedback
reference clustering vertical
DSH MCP 回归
Bio 平台：ToolContract / ToolRelease、独立 tool_docs RAG、validation/promotion、签名 site 执行、incident/repair/checkpoint recovery、readiness/audit 报表
Personal baseline：PostgreSQL-only 配置/bootstrap/doctor、插件 manifests、
ModelGateway 边界、HITL self-approval 标记、PG 备份恢复工具、
code freshness revalidation、Personal UI/runbook、可复现 baseline tag
```

尚未实现：

```text
当前环境 Task Scheduler 实际验证 / 更广生信 Agent
生产级 Excel 图表 Agent
真实 CADD / WES / GWAS workflow 与数据
真实 HPC / 集群 / quota / bind mounts 验证
B4 仪器电脑验证
Harness MCP 的 GUI profile 挂载
  正则/known-ID 自由文本 identifier 识别 / Task Scheduler 实际验证
完整生产数据集 PostgreSQL restore 耗时
```

非目标：

```text
不为 Harness 而重写主系统
不做第二套证据账本
不做自动批准
不用于临床或受监管决策
```

---

## 10. 设计文档

- [架构说明](docs/架构说明.md)
- [仲裁独立化](docs/architecture/Arbitration-Independence.md)
- [Harness 边界与 MCP 契约](docs/architecture/Harness-Boundary-and-MCP-Contract.md)
- [Agent 三契约](docs/architecture/Agent-Contracts-Design.md)
- [Bio 平台架构](docs/architecture/Bio-Platform-Architecture.md)
- [功能图](docs/architecture/Functional-Map.md)
- [审计链 v2 设计](docs/architecture/Audit-Chain-v2-Design.md)
- [Bio Agent Code 边界表](docs/architecture/Bio-Agent-Code-Boundary-Table.md)
- [Code Capability Golden Tasks](docs/ops/Code-Capability-Golden-Tasks-2026-12-18.md)
- [DSH ACP Provider Smoke](docs/ops/DSH-ACP-Provider-Smoke-2026-12-18.md)
- [Personal Baseline Plan](docs/plans/2026-12-17-personal-edition-baseline-plan.md)
- [Personal Baseline Completion Review](docs/audits/Personal-Baseline-Completion-Review.md)
- [Personal Baseline Release Note](docs/releases/Personal-Baseline-2026-12-18.md)
- [Personal Runbook](docs/ops/Personal-Runbook.md)
- [PostgreSQL Restore Drill 2026-12-18](docs/ops/PostgreSQL-Restore-Drill-2026-12-18.md)
- [Scanpy Workflow Smoke 2026-12-18](docs/ops/Scanpy-Workflow-Smoke-2026-12-18.md)
- [BioStep Registry Persistence Smoke 2026-12-18](docs/ops/BioStep-Registry-Smoke-2026-12-18.md)
- [Scanpy Worker Install Smoke 2026-12-18](docs/ops/Scanpy-Worker-Install-Smoke-2026-12-18.md)
- [Personal Baseline Architecture SVG](docs/architecture/assets/personal-baseline-architecture.svg)
- [转化医学临床数据访问与审计设计（仅设计）](docs/plans/bio-agent/04-clinical-translational-data-audit-design.md)
- [研究方案治理、审阅与执行编排设计（仅设计）](docs/plans/bio-agent/05-research-protocol-review-and-execution-audit-design.md)
- [研究执行基础设施与平台自审计设计（仅设计）](docs/plans/bio-agent/06-research-execution-infrastructure-and-platform-audit-design.md)
- [平台多租户、信任边界与第三方审计设计（仅设计）](docs/plans/bio-agent/07-platform-tenancy-trust-and-third-party-audit-design.md)
- [开发者、维护者与 Agent 代码权限设计（仅设计）](docs/plans/bio-agent/08-developer-maintainer-and-agent-code-permission-design.md)
- [治理门禁计划](docs/architecture/Governance-Gates-Plan.md)

许可证：[docs/许可证说明.md](docs/许可证说明.md)。
