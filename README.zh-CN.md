<div align="center">

# SciPal

**可本地部署、证据可追溯、由人负责最终判断的科研工作台。**

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" />
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3-000000?style=flat-square&logo=flask&logoColor=white" />
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white" />
  <img alt="Vue" src="https://img.shields.io/badge/Vue-3-4FC08D?style=flat-square&logo=vuedotjs&logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/License-AGPL--3.0-blue?style=flat-square" />
  <a href="https://doi.org/10.5281/zenodo.24753778">
    <img alt="DOI" src="https://zenodo.org/badge/DOI/10.5281/zenodo.24753778.svg" />
  </a>
</p>

<p>
  <a href="#overview">简介</a> ·
  <a href="#architecture">架构</a> ·
  <a href="#capabilities">核心能力</a> ·
  <a href="#quick-start">快速开始</a> ·
  <a href="#status">状态与边界</a> ·
  <a href="#documentation">文档</a> ·
  <a href="#citation">引用</a>
</p>

<p>
  <strong>简体中文</strong> | <a href="README.md">English</a>
</p>

</div>

<hr>

> **状态：** 架构已稳定；Personal Edition baseline 已于 `personal-baseline-2026-12-18` 打 tag；工程化治理计划 E1–E16 已完成。
> SciPal 是可本地部署的科研工作台：文献/代码 RAG、Claims 与证据、综述与 artifact、
> 独立仲裁回路、Harness 试验台。**不是**临床或受监管决策系统。
>
> 定位说明：[科研证据、执行与治理基座](docs/architecture/SciPal-Positioning.md) — SciPal 是治理优先，不是模型优先的 agent 框架。

<a id="overview"></a>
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

<a id="architecture"></a>
## 两张图看架构

### 功能图

![SciPal 功能图](docs/architecture/assets/scipal-functional-map-zh.png)

> 如果你不是软件工程师，先看这张图：你提出目标和确认关键步骤；SciPal 帮你找证据、组织工作、记录审计并产出可追溯结果。工具和外部 Agent 只帮忙，不替你拍板。

### 运行架构总览

![SciPal 五 Lane 当前架构](docs/architecture/assets/scipal-five-lane-architecture.png)

> 五 Lane：**Human / 交互与可选 agent runtime / Domain / Data / Execution**。H1–H5 归人；外部 Agent 不裁决；SciPal 自有 runtime orchestrator/worker 不依赖 DSH；scope gate 与 HITL 状态机显式存在。

更多图见 [架构图索引](docs/architecture/README.md)：详细人在回路架构、Bio 平台总览/详细架构、Personal baseline 架构。读图方法见 [功能图说明](docs/architecture/Functional-Map.md)。

<a id="capabilities"></a>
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

<a id="quick-start"></a>
## 快速开始

```bash
# 需要 PostgreSQL 16 + pgvector
# 创建 venv，安装 Python/Web 依赖，创建 .env，运行 doctor/smoke
python scripts/dev.py bootstrap

# 如有需要编辑 .env DSN，然后启动 API 和 Vite workbench（Ctrl+C 停止 Web）
python scripts/dev.py up

# 可选：检查本地前置条件和健康状态
python scripts/dev.py status
```

API 地址为 `http://127.0.0.1:5000`，Vue workbench 地址为
`http://127.0.0.1:5173`。只启动 API 可用
`python scripts/dev.py up --no-web`。数据库 DSN 和 migration 仍需按环境配置。

API 默认只监听 `127.0.0.1`。需要局域网或容器访问时，请显式设置
`SCIPAL_HOST=0.0.0.0`（容器 compose 文件已显式设置）。

第一次使用？请阅读 [研究员用户指南](docs/guides/USER-GUIDE.md)。

Personal 运维：[Personal Runbook](docs/ops/Personal-Runbook.md)。  
部署与恢复：[RUNBOOK.md](docs/RUNBOOK.md)。

<a id="status"></a>
## 状态与边界

- **Personal Edition baseline：** `personal-baseline-2026-12-18`（`7fcb834e`），见 [Personal baseline 架构](docs/architecture/assets/personal-baseline-architecture.svg)、[发布说明](docs/releases/Personal-Baseline-2026-12-18.md) 和 [completion review](docs/audits/Personal-Baseline-Completion-Review.md)。该 tag 是协议/模块 baseline，不表示所有生产路径均已端到端接线。
- **工程化治理：** E1–E16 全部完成（PR #2151–#2166），见 [工程化复盘表](docs/plans/2026-12-26-engineering-retrospective.xlsx)。
- **验证快照（2026-12-31）：** 462 endpoint paths · 476 route+method · 43 blueprint groups · 156 locked migrations · 3790 unit/integration tests（77 skipped）；默认套件与环境套件分开统计。未运行 PostgreSQL/运行环境套件时，环境测试会显示为 skipped；发布前需运行 `scripts/run_tests.py --require-test-db`。实际数量由 `reports/test-suite-map.json` 生成。

完整交付证据、已知边界和非目标见 [状态、边界与验证](docs/status/README.zh-CN.md)。不要把“模块/协议已实现并测试”等同于“每条生产路径都已完整接线”。

<a id="documentation"></a>
## 文档

- [文档索引](docs/README.md) / [架构图索引](docs/architecture/README.md)
- [开发指南](docs/guides/README.md) / [API 参考](docs/api/README.md) / [契约索引](docs/contracts/README.md)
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

<a id="citation"></a>
## 引用

如果在研究中使用 SciPal，请引用归档的软件版本：

```text
Concept DOI: 10.5281/zenodo.24753778
Concept URL: https://doi.org/10.5281/zenodo.24753778
Current archived release DOI: 10.5281/zenodo.25833916
Current archived release URL: https://doi.org/10.5281/zenodo.25833916
```

机器可读引用信息见 [CITATION.cff](CITATION.cff)。
