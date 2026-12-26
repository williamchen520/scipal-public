# BioAgent 代码生产能力 — 设计边界表（讨论稿）

> 状态：Accepted design（讨论稿已确认）；核心 code capability 已实现（见 §9）
> 日期：2026-12-19
> 范围：BioAgent 的代码理解、代码生产、验证、冻结、复用，以及 DSH 作为可选 provider 的边界
> 关联：Agent contracts、Bio run/step、ToolContract/ToolRelease、CodeRAG、CodeWorkspace/CodeDerivation、sandbox、ToolInspector、Harness
> 审计链设计：[Audit-Chain-v2-Design](Audit-Chain-v2-Design.md)

## 0. 定义

```text
BioAgent = 科学执行能力 × 代码生产能力 × 治理能力
```

```text
BioTool     固定插件/固定步骤；是一个能力样本
BioAgent    能理解、组合、编写、验证、冻结和复用新分析能力的 Agent
ToolContract 代码和能力沉淀为可审批、可复用的契约
审计链       Agent 的记忆：参数、代码、环境、证据、审批和失败
```

一个只能调用固定插件、不能理解代码或生产新分析能力的 adapter，准确的定位是
**BioTool / BioExecutor**，不是完整的 BioAgent。BioAgent 可以内部委托
`CodeAuthor` 角色或外部 provider 去写代码，但 BioAgent 对结果负责。

## 0.1 DSH coding 与生信编码能力：三层结构

DSH 的编码能力是 **L1 通用编码生产力**；我们要的生信编码能力是 **L1 + L2 + L3 的闭环**。
DSH 可以写出生信代码，但“代码能运行”不等于“它可以作为科学方法被使用”。

![DSH coding 与生信编码能力三层图](assets/scipal-code-capability-layers-zh.png)

| 层级 | 能力 | 成功标准 | 责任归属 |
|---|---|---|---|
| L1 通用编码能力 | 读仓库、写代码、补测试、修 bug、重构、多文件修改 | 能运行、测试通过、可维护 | DSH 强项；本地模型或 DSH 都可作为 provider |
| L2 生信领域能力 | 方法选择、参数语义、单位、参考基因组、批次、QC、数据假设、工具版本、失败模式 | 方法合理、参数有依据、结果可解释 | SciPal 定义与验收；DSH 可协助，但需要领域证据与约束 |
| L3 科研治理能力 | 证据引用、可复现、沙盒执行、签名结果、人工审批、冻结、晋升、审计、事故修复 | 可复现、可审计、责任清晰 | SciPal 自持；DSH 不负责 |

### DSH 可以做什么

```text
作为 L1 的可选 coding provider：
  读代码/仓库、提出代码 diff、补测试、分析失败、提出修复候选

作为领域助手（需要额外证据与工具）：
  在给定方法、参数、工具和证据约束下，协助 L2 的代码生产
```

### DSH 不负责什么

```text
不决定方法学是否适用
不决定参数默认值是否合理
不决定临界参数变更是否需要重新验证
不决定代码是否可进入 ToolContract / ToolRelease
不批准、不冻结、不发布、不代替人类负责
```

### 为什么这个区分重要

```text
代码通过测试，只能说明“程序按预期运行”；
生信编码还需要说明“这个程序产生的结果是否科学上可信”。

例如：
  min_genes 是否适合当前数据集？
  参考基因组和基因注释版本是否正确？
  batch / donor 是否被正确处理？
  QC、敏感性和复现结果是否符合预期？
  关键参数变更后是否需要重新验证？
```

### 当前实现映射

```text
L1 provider:
  LocalCodeAuthoringProvider（默认；CodeRAG + SciPal model）
  build_code_authoring_provider（默认 local_model）
  DshAcpCodeAuthoringProvider（可选）
  两者都只产出 CodeProposal

L2 入口:
  effective parameter extraction
  code capability golden tasks
  ToolContract / ToolInspector / 领域参数契约

L3 验收:
  CodeWorkspace -> sandbox + signed attestation
  -> human review / ToolRelease draft
  -> derivation freeze -> ToolRelease approval
  -> Audit / BioRun / incident-repair
```

因此，DSH 是 L1 的生产力，不是 L2/L3 的权威；替换 DSH 不会改变 SciPal 的验收链。

### 默认路径与 DSH 定位

```text
BioAgent 代码能力默认：
  SciPal CodeRAG + SciPal model client
  -> LocalCodeAuthoringProvider
  -> CodeProposal

DSH / 其他外部 coding agent：
  显式 opt-in（SCIPAL_BIO_CODE_PROVIDER=dsh）
  是备选 provider，不改变本地默认路径
  主要服务于 SciPal 自身的维护和开发

已接入的实际代码入口：
  POST /api/code/libraries/<library_id>/implement
  -> build_code_authoring_provider（默认 local_model）
  -> CodeProposal + citations / parameters

Worker 入口：
  agent task type bio_code_author
  -> scheduler worker execute_bio_code_author
  -> build_code_authoring_provider（默认 local_model）
  -> CodeProposal result
  可选：code_workspace_id + workspace_id
    -> CodeWorkspace candidate derivation（test_status=not_run）

路由测试在不配置 DSH 的情况下通过。
```

`SCIPAL_BIO_CODE_PROVIDER` 未设置时使用 `local_model`；DSH 不可用时，本地
BioAgent 代码路径仍然完整可用。

## 1. 角色边界

| 角色 | 主要职责 | 可以 | 不可以 |
|---|---|---|---|
| BioTool / Plugin | 固定能力的可执行样本 | 接收契约参数、执行、返回指标/证据/失败 | 自己决定方法、修改自身生产代码、批准自己 |
| BioAgent | 选择方法、组织执行、QC、解释结果、必要时停下来 | 调用 BioTool、委托 CodeAuthor、发起代码验证、提出 claim/evidence | 自批、直接写 claim/arbitration、绕过已有 ToolContract |
| CodeAuthor | 代码理解、脚本/流程编写、测试和修复建议 | 读代码/包/文档、在 CodeWorkspace 中提出 diff、写测试、提出修复 | 直接改生产插件、直接执行宿主代码、批准代码、绕过 sandbox |
| BioReviewer | 独立审查代码、参数、结果和风险 | 审查、拒绝、要求复现或补测 | 与 CodeAuthor 同一身份自审；替代人类最终决定 |
| Human | 目标、批准、冻结、发布和最终责任 | 批准、拒绝、冻结、发布、关闭 incident | 把最终责任委托给 Agent 自动完成 |
| DSH（可选） | 外部 agent runtime / coding provider | 通过 ACP stdio 或 MCP/HTTP 提供建议代码、分析和修复候选 | 成为 SciPal 的 runtime 硬依赖；直接写 DB；持有审批权 |

## 2. 硬边界

| ID | 边界 | 建议决定 | 必须允许 | 必须禁止 |
|---|---|---|---|---|
| B1 | 角色分类 | BioAgent 必须声明代码生产能力；固定插件/工具不冒充 BioAgent | BioAgent 委托 CodeAuthor；纯执行器声明为 BioTool/BioExecutor | 用“配置错误”掩盖没有代码能力；同一 agent 既生成又批准 |
| B2 | 生产能力归属 | SciPal 拥有 CodeRAG、CodeWorkspace、sandbox、测试、审批和冻结；provider 只提供候选 | 本地模型、DSH 或其他 provider 通过统一 port 接入 | 把 DSH 变成唯一 code provider；provider 直接写生产代码或 DB |
| B3 | 代码写入 | CodeAuthor 只能在隔离 CodeWorkspace 中产生文件/diff | base snapshot、branch、diff、文件清单、code digest | 直接修改 `services/`、`agent_plugins/bio/` 生产文件或运行中的插件 |
| B4 | 插件边界 | 插件是冻结样本；BioAgent 可以读、分析、组合，但不能直接改生产插件 | 生成新的候选插件、流程或 wrapper，进入晋升链 | 运行时自改插件；无版本地覆盖已有插件 |
| B5 | 契约边界 | 生产代码必须落为 CodeDerivation/ToolContract/ToolRelease 的候选 | 参数 schema、critical parameters、code/env/reference digest、测试、失败模式 | 代码绕过参数契约；无 ToolContract 直接进生产执行 |
| B6 | 参数与关键参数 | 生成代码里的 effective parameters 必须可抽取并进入审计链 | 默认值、覆盖值、单位、来源、审批、影响节点；关键参数变更触发重验证 | 在代码中隐藏阈值/默认值/参考路径；只记录最终字符串 |
| B7 | 数据边界 | CodeAuthor 默认只看到 schema、元数据、公开源码/文档和已批准证据 | 脱敏摘要、样本设计元数据、数据分类 | 原始/混合数据发给外部 provider；把 raw 数据路径拼进 prompt 作为数据本身 |
| B8 | 执行边界 | 不可信代码只在隔离 sandbox 中运行 | 固定环境、资源限制、超时、无宿主 fallback、日志和 artifact hash | 在宿主直接执行生成代码；用宿主机环境替代锁定环境；静默联网 |
| B9 | 供应链 | 代码/包/环境形成 SBOM 和 license 记录 | 依赖锁定、包版本、容器/镜像 digest、license/SBOM、安全扫描 | 任意安装未审批包；使用来源不明二进制；无限制网络安装 |
| B10 | 审批与自审 | 代码晋升必须有人类可追溯的 review；生成者不能自批 | Personal Edition 可按配置使用显式 self-approval；institution 建议独立 reviewer | 代码作者自审即冻结；Agent 修改自己的审批逻辑或权限 |
| B11 | 审计边界 | 审计链记录代码生成和执行全链路；代码本身不是证据 | provider/model/version、prompt/evidence refs、diff、code/env digest、测试、参数、审批、run | 只记“agent 已完成”；用 audit 代替 evidence；用生成代码代替验证结果 |
| B12 | 运行边界 | 生成代码必须作为 BioRun/step 的受控版本执行 | code digest、effective parameters、gates、checkpoint、incident、artifact refs | 生成代码绕过 BioStep/BioRun；跳过 gate；修改旧 run 以覆盖历史 |
| B13 | 平台表面 | 收敛 `services/agents/builtin_agents` 和 `agent_plugins/bio` 的 Bio 边界 | 一个 BioAgent/插件注册面；一套 capability contract | 新 BioAgent 在两个表面各自生长协议；同一能力双写 |
| B14 | 评估边界 | 代码能力必须有 golden task 和回归 | fixture、预期输出范围、smoke、复现、跨版本回归、Harness assertion | 只凭一次成功运行或单次 PBMC3K smoke 称为可信能力 |
| B15 | DSH 边界 | DSH 是可选外部 coding provider，不是 runtime 依赖 | 版本化 provider adapter；无 DSH 时本地 provider/模板降级；DSH 不可用时核心仍运行 | 把 DSH 行为当 SciPal 事实；让 DSH 持有数据/DB/审批权；让 DSH 成为不可替换依赖 |

## 3. 代码能力契约草案

### 3.1 BioCode capability

```text
BioCodeCapability
  role: executor | planner | author | reviewer
  can_analyze_source: bool
  can_author_code: bool
  can_patch_code: bool
  languages: [python, r, shell, nextflow, snakemake, wdl, cwl]
  package_managers: [pip, conda, renv]
  workflow_dsls: [...]
  provider: local_model | dsh | other
  sandbox_required: true
  network_default: false
  tests_required: true
  review_required: true
  data_access: metadata_only | schema_only | approved_data
```

### 3.2 三个一类产物

```text
CodeAnalysis
  target package/repo/version
  entrypoint / CLI / API / config
  parameters and defaults
  dependencies / licenses / SBOM
  input/output contract
  failure modes / known issues
  evidence refs

CodeProposal
  goal
  base snapshot / base commit
  files / diff
  workflow / script
  environment / lock
  tests / fixtures
  expected outputs
  limitations / risks
  citations
  provider/model/version

CodeArtifact
  code digest / patch digest
  environment digest
  test results
  SBOM / license
  reviewer
  approval / status
  base ToolContract / ToolRelease
```

### 3.3 Provider port

```text
CodeAuthoringProvider.analyze(request) -> CodeAnalysis
CodeAuthoringProvider.propose(request) -> CodeProposal
CodeAuthoringProvider.repair(request) -> CodeProposal
```

Provider 可以是本地模型、DSH 或其他 coding agent。SciPal 负责：

```text
workspace -> sandbox -> tests -> review -> freeze -> ToolContract/ToolRelease
```

## 4. 建议的闭环

```text
Understand
  CodeRAG / package metadata / source / docs / tool inspector
    ->
Propose
  CodeProposal + diff + env lock + tests + expected outputs
    ->
Verify
  static check -> unit/smoke -> sandbox -> reproducibility -> supply chain
    ->
Review
  independent reviewer or human; no self-approval
    ->
Freeze
  code digest + env digest + test record + approval
    ->
Run
  BioRun/step with effective parameters, gates, artifacts, audit
    ->
Repair
  incident -> log/traceback -> minimal repro -> patch -> review -> rerun
```

## 5. 与关键参数审计链的关系

关键参数审计链必须覆盖：

```text
参数名 / 类型 / 单位 / 默认值 / 覆盖值 / 来源
critical / non-critical
审批人 / 审批时间 / 理由
影响的节点 / checkpoint / 是否需重跑
代码默认值与运行 effective value
```

特别约束：

```text
生成代码不得隐藏 critical parameters。
代码作者可以提出新参数，但新参数必须先进入参数契约和 review，才能执行。
任何改变 critical parameter、reference、code、image 的变更，都产生新的版本。
```

## 6. 当前 SciPal 可复用的基础

```text
CodeRAG
  repo / package / symbol / import / call graph / source metadata / sandbox

code_rag/implement.py
  基于 evidence 的代码 proposal、路径/后缀/大小/语法/citation 校验
  proposal only; not written, not applied, not executed

services/runtime/code_workspaces.py
  CodeWorkspace / CodeDerivation / patch hash / tests / SBOM / candidate

sandbox
  隔离执行、资源限制、artifact hash

ToolInspector
  CLI / schema / critical parameter hints / draft contract

ToolContract / ToolRelease
  code digest / image digest / params schema / gate policy / failure modes

BioRun / BioStep / BioValidation / BioIncident
  run/step/checkpoint/gate/validation/incident/repair

Harness
  trials / assertions / traces
```

当前主要缺口：

```text
没有统一的 BioAgent CodeAuthoring capability 和 provider port
没有把 CodeRAG -> CodeWorkspace -> sandbox -> ToolContract -> ToolRelease 串成闭环
生成代码的 effective parameter 抽取和 critical parameter 审计不完整
services/agents/builtin_agents 已作为 production builtin adapter surface；agent_plugins/bio 保持插件表面
没有 code capability 的 golden tasks / 回归标准
```

## 7. 决策记录（2026-12-18 已确认）

用户确认：8 条按建议，架构选择 **A**。

| # | 决策 | 结论 |
|---|---|---|
| D1 | BioAgent 是否都必须有代码能力 | BioAgent 类必须有，可委托 `CodeAuthor`；纯固定插件叫 BioTool/BioExecutor |
| D2 | CodeAuthor 是独立 Agent 还是 BioAgent 子角色 | 子角色/provider；BioAgent 对最终结果负责 |
| D3 | Personal Edition 代码晋升是否允许 self-approval | 允许按现有配置显式 self-approval，但必须有 actor/reason/time 和审计；机构版应独立 review |
| D4 | DSH 的角色 | 可选 coding provider，不是 runtime 依赖；BioAgent 代码能力默认走本地 provider；DSH 主要服务 SciPal 自身维护/开发 |
| D5 | CodeAuthor 是否允许看原始数据 | 默认只看 schema/元数据/公开源码/已批准证据；执行代码的 sandbox 才看批准数据 |
| D6 | 第一批支持语言/生态 | Python + R + shell + Nextflow/Snakemake；WDL/CWL 后置 |
| D7 | 代码生成的审计是否保存完整 prompt | 至少记录 provider/model/version、证据 refs、输出 diff；敏感 prompt 受控 |
| D8 | 生成代码是否直接进入仓库 | 只进入 CodeWorkspace/分支；review/freeze 后才晋升为插件或 ToolContract |
| D9 | CodeAuthoring 能力归属 | **A：SciPal 自持 CodeAuthoring；DSH 是可选 provider，不是宿主或依赖** |

## 8. 非目标

```text
不要求每个 BioTool 都会写代码
不允许 Agent 自审或自批代码
不允许生成代码直接覆盖生产插件
不允许生成代码绕过 ToolContract/ToolRelease
不允许 DSH 成为必需 runtime 或数据库/审批权威
不允许把“代码生成成功”当成“科学结果成立”
```

## 9. Option A 的实现顺序

```text
1. Contract
   BioCodeCapability / CodeAnalysis / CodeProposal / CodeArtifact
   CodeAuthoringProvider port

2. Local provider first
   CodeRAG + code_rag/implement.py + deterministic templates
   no DSH dependency

3. Workspace / Sandbox / Test loop
   CodeWorkspace -> sandbox -> unit/smoke -> supply chain checks

4. Promotion
   review -> freeze -> ToolContract / ToolRelease

5. DSH adapter
   optional CodeAuthoringProvider implementation
   last, not first
```

首个实现切片只做契约和本地 provider，不把 DSH 接进关键路径。

当前实现状态（2026-12-19）：

```text
已实现：
  services/agents/bio_code.py
    BioCodeCapability
    CodeAnalysis / CodeProposal / CodeArtifact
    CodeAuthoringProvider protocol
    LocalCodeAuthoringProvider (CodeRAG + code_rag/implement.py; proposal only)
  tests/test_bio_code_contracts.py
  code implement/execute requires require_human_action()
  CodeProposal -> CodeWorkspace candidate derivation, test_status=not_run
  sandbox worker signs test result; SciPal verifies HMAC + proposal digest
  direct derivation creation accepts test_status=not_run only
  ToolRelease creation requires human action and candidate/test evidence
  ToolRelease draft creation freezes derivation -> status=approved
  Python/Nextflow/R/shell/YAML/Snakemake effective parameter extraction; hidden critical constants flagged
  optional DSH ACP v1 stdio provider (SCIPAL_DSH_ACP_COMMAND)
  CodeProposal includes effective/critical/hidden parameter metadata
  code capability golden tasks for parameter and proposal contracts
  CodeAuthor propose_tests surface with test-file validation

尚未实现：
  real installed-DSH ACP integration test (transport OK; model auth missing)
```
