# SciPal — 人在回路的科研智能体工作台

> **状态：** 架构已稳定；Personal Edition baseline 已于 `personal-baseline-2026-12-18` 打 tag；工程化治理计划 E1–E16 已完成。
> SciPal 是可本地部署的科研工作台：文献/代码 RAG、Claims 与证据、综述与 artifact、
> 独立仲裁回路、Harness 试验台。**不是**临床或受监管决策系统。
>
> 定位说明：[科研证据、执行与治理基座](docs/architecture/SciPal-Positioning.md) — SciPal 是治理优先，不是模型优先的 agent 框架。

**简体中文** | [English](README.md)

## SciPal 是什么

SciPal 不是单一聊天机器人，也不是把主系统改造成 Harness。它是**工作台 + 独立控制面**：

```text
人
  ├─ 浏览器 / Web UI
  └─ 可选外部 agent runtime（MCP/HTTP）
        │
        ▼
SciPal API / MCP gateway
  ├─ 文献 RAG / 代码 RAG
  ├─ Bio 平台（ToolContract / validation / execution / incident）
  ├─ Claims / Evidence / Review / Artifacts
  ├─ 独立仲裁
  ├─ Harness 试验台
  └─ Agent 插件
```

核心规则：

```text
人负责目标和最终决策。
Agent 负责执行。
SciPal 负责证据、账本、审计和状态。
仲裁负责冲突裁决，并且不依赖任何 Agent。
```

DSH 是可选外部 agent runtime 和维护工具，只通过 MCP/HTTP 接入 SciPal；SciPal 自有 orchestrator/worker 不依赖 DSH。DSH 不拥有 SciPal 的证据、审批、审计，也不直接写数据库。

## 适合谁

- **研究人员**：需要基于证据的文献、claims、代码和 review artifact。
- **研究工程师**：需要编写代码、在 sandbox 中测试，并提交到已注册设备或执行后端。
- **维护者 / 审计者**：需要明确的 HITL 审批、provenance、审计链和回滚记录。

**不适合**：自动批准、临床或受监管决策，以及“模型输出天然可信”的假设。

## Hero Case：看起来合法，不等于真的能工作

一个 agent 给 `src/mathmod.py` 加 docstring 时，交出了结构合法但会重写整个文件的 proposal，悄悄删掉了已有的 `sub()` 函数。SciPal 在真实 sandbox 中运行测试并捕获：

```text
AttributeError: module 'mathmod' has no attribute 'sub'
```

保留 `sub()` 后，同样的测试通过。SciPal 的卖点不是“agent 更聪明”，而是 agent 的科研行为可以被检查、记录、审阅，然后再决定是否接受。

- [Hero Case 报告](docs/ops/Code-Workbench-Hero-Case-2026-12-23.md)
- [演示稿](docs/ops/Code-Workbench-Hero-Case-Demo-Script.md)
- [真实数据验证](docs/ops/Scanpy-PBMC3K-Case-2026-12-23.md)
- [隐藏关键参数案例](docs/ops/Code-Workbench-Parameter-Case-2026-12-23.md)
- 浏览器页面：`/hero-case.html`
- 一条命令 demo：`python scripts/run_hero_case_demo.py`

## 两张图看架构

### 功能图

![SciPal 功能图](docs/architecture/assets/scipal-functional-map-zh.png)

> 如果你不是软件工程师，先看这张图：你提出目标和确认关键步骤；SciPal 帮你找证据、组织工作、记录审计并产出可追溯结果。工具和外部 Agent 只帮忙，不替你拍板。

### 运行架构总览

![SciPal 五 Lane 当前架构](docs/architecture/assets/scipal-five-lane-architecture.png)

> 五 Lane：**Human / 交互与可选 agent runtime / Domain / Data / Execution**。H1–H5 归人；外部 Agent 不裁决；SciPal 自有 runtime orchestrator/worker 不依赖 DSH；scope gate 与 HITL 状态机显式存在。

更多图见 [架构图索引](docs/architecture/README.md)：详细人在回路架构、Bio 平台总览/详细架构、Personal baseline 架构。读图方法见 [功能图说明](docs/architecture/Functional-Map.md)。

## 核心能力

- **研究与证据**：文献/代码 RAG、claims、evidence refs、review、artifacts 与 publication renditions。
- **独立仲裁**：冲突 case/decision 与 RAG Agent 分离；Agent 不直接写仲裁表。见 [Arbitration-Independence.md](docs/architecture/Arbitration-Independence.md)。
- **Agent 与插件模型**：AgentManifest / AgentResult / ArbitrationIntake 契约；插件生命周期、依赖和权限；通过 Agent 插件扩展能力而不改仲裁核心。见 [Agent-Contracts-Design.md](docs/architecture/Agent-Contracts-Design.md) 和 [Plugin-SDK.md](docs/architecture/Plugin-SDK.md)。
- **代码与 Bio 执行**：code proposal、sandbox 测试、CodeWorkspace derivation、ToolContract/ToolRelease 门禁、签名 site 执行、执行站点与外设契约。见 [Execution-Backend-Contract.md](docs/architecture/Execution-Backend-Contract.md) 和 [External-Execution-Contracts.md](docs/architecture/External-Execution-Contracts.md)。
- **Harness**：受控 trial、snapshot、assertion、trace、replay/compare。见 [Harness-Boundary-and-MCP-Contract.md](docs/architecture/Harness-Boundary-and-MCP-Contract.md)。
- **治理**：HITL 审批、actor/object 授权、权限维度、审计链、prompt/密钥边界与策略门禁。
- **可观测与运维**：执行指标/SLO、Decision Trace、DAG 重试/幂等、项目级配额、离线发布/回滚工具。

Bio 平台详细视图：

- [详细架构图](docs/architecture/assets/scipal-detailed-architecture.png)
- [Bio 平台架构总览](docs/architecture/assets/bio-platform-overview.svg)
- [Bio 平台详细架构](docs/architecture/assets/bio-platform-detailed.svg)
- [Bio-Platform-Architecture.md](docs/architecture/Bio-Platform-Architecture.md)

## 快速开始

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

## 状态与边界

- **Personal Edition baseline：** `personal-baseline-2026-12-18`（`7fcb834e`），见 [Personal baseline 架构](docs/architecture/assets/personal-baseline-architecture.svg)、[发布说明](docs/releases/Personal-Baseline-2026-12-18.md) 和 [completion review](docs/audits/Personal-Baseline-Completion-Review.md)。该 tag 是协议/模块 baseline，不表示所有生产路径均已端到端接线。
- **工程化治理：** E1–E16 全部完成（PR #2151–#2166），见 [工程化复盘表](docs/plans/2026-12-26-engineering-retrospective.xlsx)。
- **验证快照（2026-12-26）：** 456 endpoint paths · 470 route+method · 42 blueprint groups · 147 locked migrations · 2892 unit/integration tests（0 skipped）；本地合并门禁通过。

完整交付证据、已知边界和非目标见 [状态、边界与验证](docs/status/README.zh-CN.md)。不要把“模块/协议已实现并测试”等同于“每条生产路径都已完整接线”。

## 文档

- [文档索引](docs/README.md) / [架构图索引](docs/architecture/README.md)
- [架构说明](ARCHITECTURE.md) / [详细架构](docs/架构说明.md)
- [功能图说明](docs/architecture/Functional-Map.md)
- [Bio 平台架构](docs/architecture/Bio-Platform-Architecture.md)
- [Personal Baseline Completion Review](docs/audits/Personal-Baseline-Completion-Review.md)
- [工程化复盘表（E1–E16）](docs/plans/2026-12-26-engineering-retrospective.xlsx)
- [Plugin SDK](docs/architecture/Plugin-SDK.md) / [Decision Trace](docs/architecture/Decision-Trace.md)
- [STRIDE / OWASP LLM 威胁模型](docs/security/STRIDE-OWASP-LLM-Threat-Model.md)
- [离线发布 runbook](docs/ops/Offline-Release.md)
- [开发流程规范](docs/开发流程规范.md) / [工程治理门禁规范](docs/工程治理门禁规范.md)
- [完整设计文档索引](docs/README.md)

许可证：[docs/许可证说明.md](docs/许可证说明.md)。
