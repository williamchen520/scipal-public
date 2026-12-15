# Bio 工具契约、知识巡查、执行与审计平台计划书（v0.1）

> 日期：2026-12-15  
> 状态：planned；当前阶段 K0  
> 机器可读：`03-bio-platform-knowledge-execution-plan.json`  
> 关联计划：  
> - `00-execution-plan`：B0–B9  
> - `01-product-workbench-plan`：W0–W8  
> - `02-scanpy-workflow-validation-plan`：S0–S3 / S4.0  
> 目标：把平台从“文献 RAG + 执行工具”升级为“工具契约—代码—参数—执行—结果—审计”的闭环平台。

---

## 1. 定位

```text
平台不是单纯的文献 RAG，也不是单纯的执行器
平台是 Bio 工具知识、代码、参数、结果的可审计运行底座
```

两层产品：

```text
知识生产层
  文献 RAG
  综述/论文
  ToolContract
  参数和证据

执行平台层
  Case / Plan / Run / Step
  Site / HPC
  Review / Audit
  Evidence / Claim / Report
```

共享：

```text
evidence / citation / source version
review / decision trace
artifact / provenance
```

必须保持：

```text
AI 生成的综述/论文不能成为自己代码/参数/结果审批的循环自证证据
```

## 2. 已有底座（复用，不重做）

| 已完成 | 内容 |
|---|---|
| B0–B9 | 拓扑、SiteRunner、SiteJob、HPC adapter、CodeWorkspace、ToolRelease、BioCase/Graph/Report/Review |
| W0–W8 | Case List/Cockpit、Plan、Run/QC、Report、Code Workbench、Site/Data、模式、验收 |
| S0–S3 | Scanpy PBMC3K、step/checkpoint/branch、sampling/validation/promotion、L1/L2/L3 E2E |
| S4.0 | Scanpy HPC step adapter，Slurm/TES scheduler 接口 |
| 已有审计链 | ToolRelease human approval、computed evidence、claim、review、report signoff、decision trace、human action |

不再新增：

```text
第二套 claim / evidence / arbitration
第二套 report signoff
第二套 human action
第二套站点执行模型
```

## 3. 核心原则

### 3.1 审计对象

```text
code
params
result
```

站点和 HPC 是执行位置；UI 是仲裁/审计工作面。

### 3.2 一个运行时，N 个工具契约，M 个 assay 流程

```text
通用 runtime：一次
ToolContract：每个工具一次
Adapter：按工具类型/非标准边界
Assay Workflow：每种分析场景一次
```

不做一个能吞并所有生物语义的万能抽象；也不为每个脚本重写审批、审计和 UI。

### 3.3 巡查一次，契约常驻

```text
新工具接入/升级
  -> 巡查
  -> 测试
  -> 人工仲裁
  -> ToolContract approved

后续复用
  -> 不重新巡查
  -> 校验参数值
  -> 按 critical / gate_policy 执行
  -> run
```

### 3.4 文档域和文献域分开

```text
同一套 RAG 基础设施
不同 collection / namespace
不同 metadata schema
不同 ranking / extraction policy
```

官方说明、CLI help、schema 与论文/指南不混库、不混合打分。

### 3.5 不自动自证

```text
Agent 可以作为 submitter
Agent 不能成为 reviewer
Agent 不能批准自己的代码/参数/结果
```

Regulated/Clinical Mode：

```text
submitter != reviewer
关键代码/参数/报告独立复核
```

Research Mode：

```text
同一 human 可提交并批准
但仍记录独立的提交/批准动作
```

## 4. 总体架构

```text
知识域
  tool_docs / cli_help / schema / release_note / papers / guidelines
        |
        v
ToolInspector
  代码提取 + 文档提取 + 文献证据
        |
        v
ToolContractDraft
        |
        v
人工 review / arbitration
        |
        v
ToolContract approved
        |
        +--------------------------+
        |                          |
        v                          v
CodeWorkspace / Derivation     PlanRevision / params
        |                          |
        v                          v
ToolRelease approved          Case / Run / Step
        |                          |
        +-----------+--------------+
                    |
                    v
              Site / HPC 执行
                    |
                    v
          Checkpoint / Metrics / Artifacts
                    |
                    v
      Evidence / Claim / Review / Decision
                    |
                    v
                Report
                    |
                    v
          新证据 / 新参数 / 新代码
                    |
                    v
        ToolContract 升级 / 重新巡查
```

## 5. 核心对象

| 对象 | 职责 |
|---|---|
| ToolContract | 工具知识、参数语义、critical/gate、文档与文献证据 |
| ToolRelease | 可执行发布：代码/镜像/依赖/entrypoint/SBOM/license |
| WorkflowContract | 多工具节点、gate/checkpoint、参数归属 |
| PlanRevision | 本次参数/计划版本与参数快照 |
| Run / RunStep / Checkpoint | 执行、门禁、checkpoint、恢复 |
| SamplingPlan / Manifest | L1/L2 分层抽样和可复现 hash |
| ValidationRecord / Promotion | 测试证据、human promotion、L3 准入 |
| Evidence / Claim / Review | 结果证据和争议仲裁 |
| DecisionTrace / Report | 审计轨迹与正式输出 |

### 5.1 ToolContract

```text
contract_id
tool_id
tool_version
contract_hash
status:
  draft -> inspected -> in_review -> approved -> deprecated -> retired
code_digest
image_digest
entrypoint
license / SBOM

docs_snapshot:
  tool_id / version / doc version / URL / retrieved_at / sha256

params_schema
param_meta:
  type / unit / default / allowed_range
  critical / gate_policy
  rationale / provenance
  evidence_refs
  confidence
  conflicts

notes
known_issues
recommended_checks
failure_modes
validation_refs
approved_by / approved_at
```

`ToolRelease` 绑定 `contract_hash`。正式执行对象：

```text
approved ToolRelease
+ approved ToolContract
+ frozen PlanRevision
+ validation / promotion
+ site
```

### 5.2 参数分级

```text
execution       线程、内存、队列、临时目录
workflow        input/output、batch、临时路径
analysis        min_genes、pct_mito、resolution、MAF、genome_build
provenance      reference genome、database/version、model weights
clinical        diagnostic cutoff、ACMG rule、report conclusion
```

规则：

```text
低风险：schema/资源校验
分析参数：代码 + 官方文档 + 必要时人
critical：代码 + 官方文档 + 测试 + human gate
临床参数：guideline + human，禁止 Agent 自批
```

## 6. ToolInspector

### 6.1 输入

```text
源码
CLI --help
argparse / click / typer / Pydantic / JSON Schema
Nextflow / CWL / WDL / config
release notes
官方文档 / 手册 / model card
文献 / 指南
```

### 6.2 提取器（按框架，不按工具）

```text
PythonArgparseExtractor
ClickTyperExtractor
PydanticJsonSchemaExtractor
NextflowParamExtractor
CwlWdlExtractor
ModelConfigExtractor
CliHelpExtractor
HtmlDocExtractor
PdfTableExtractor
```

### 6.3 证据层级

```text
code/cli/schema：参数名、类型、默认值、实际行为
official docs：语义、范围、版本差异、注意事项
literature：原理、方法、历史阈值、生物学/临床意义
guideline：criticality、gate、临床规则
community：低置信线索
```

规则：

```text
没有证据的字段不能成为高置信 critical
文献不能覆盖当前版本代码默认值
文档版本不匹配必须标记
官方文档与代码冲突必须保留 conflict 转人工
```

### 6.4 文档域与文献域

```text
tool_docs collection
  metadata：tool_id、tool_version、doc_version、section、source_url、sha256
  query：参数名 + 版本 + section

literature collection
  metadata：DOI/PMID、year、study type、population、claim
  query：方法/参数/指南/临床证据
```

查询：

```text
先按 tool_id + tool_version + source_kind 过滤
再检索
不把 docs 和 papers 合并成一个总分
```

### 6.5 L1 敏感性测试

```text
候选 critical 参数
  -> L1 小样本
  -> 改动参数
  -> 观察 metrics/artifact/cluster/marker 变化
  -> result_sensitive
```

测试结果作为 critical/gate 判断的证据，不自动决定 critical。

## 7. 巡检、冻结与复用

### 7.1 新工具接入

```text
ToolInspector
  -> ToolContractDraft
  -> human review
  -> L1/L2 validation
  -> ToolContract approved
```

### 7.2 后续复用

```text
new case
  -> select tool_id/version
  -> find approved ToolContract by contract_hash
  -> validate actual params
  -> apply critical/gate policy
  -> no ToolInspector
  -> run
```

### 7.3 重新巡查触发

```text
代码 digest 变化
image / dependencies 变化
工具版本变化
CLI/API 参数变化
reference genome / database / model weights 变化
官方文档关键更新
validation 失败
生产事故 / 临床反馈
新 assay / 数据类别
```

普通参数调整：

```text
contract 范围内 -> 新 PlanRevision -> gate -> checkpoint branch
超出范围 -> 必须修改 contract，不能运行时覆盖
```

## 8. 分层验证与正式执行

```text
L0 synthetic/unit
L1 smoke
L2 stratified representative
L3 full/production
```

正式 L3 准入：

```text
approved L2 validation
code_digest 匹配
plan_hash 匹配
sampling manifest 可追溯
```

## 9. 提交、审计、留痕

角色：

```text
submitter
reviewer
executor
auditor
```

记录：

```text
subject_type / subject_id
submitted_by / submitted_at
reviewed_by / reviewed_at
approved_by / approved_at
decision / rationale
before_hash / after_hash
evidence_refs
```

复用：

```text
bio_review_records
bio_decision_traces
computed evidence / claim
human action
report signoff
```

规则：

```text
Agent 不能自批
Clinical Mode 提交人与批准人分离
Research Mode 同人可操作但动作分开记录
```

## 10. 知识内循环

```text
文献/文档
  -> ToolContract
  -> 代码/参数
  -> 执行
  -> 结果/证据
  -> 仲裁
  -> 报告
  -> 新问题/新证据
  -> ToolContract 新版本
```

边界：

```text
系统可以写综述/论文
但不能让该生成内容单独成为自己代码/参数审批的证据
必须保留原始引用、代码事实、测试结果、人工 review
```

## 11. 阶段表

| 阶段 | 目标 | 关键任务 | 验收 |
|---|---|---|---|
| K0 | 计划与边界冻结 | 本计划；ToolContract 与现有模型映射；职责/安全边界 | 计划评审；不新增审计链 |
| K1 | ToolContract 模型 | contract schema/status/hash；ToolRelease 绑定；审批流程 | 一个 approved ToolContract 可持久化/复用 |
| K2 | ToolInspector v0.1 | code/CLI/schema 提取；docs RAG；literature 证据；draft | Scanpy/CADD 生成有 citation 的草案 |
| K3 | 巡检 review 与冻结复用 | human review/approval、状态机、run 准入复用 | 复用路径不调用 Inspector |
| K4 | Adapter 与 site/HPC | CLI/Python/Nextflow adapter；S4.1 site job/signed bundle；HPC adapter | 同一契约在本地与 fake scheduler 可执行 |
| K5 | 验证与 promotion | L1/L2 sampling、敏感性、validation、L3 准入；多工具族验证 | L2 promotion 后才能 L3 |
| K6 | 结果仲裁与知识内循环 | claim/evidence/review/decision/report；论文/综述证据关联 | 代码/参数/结果审计链完整 |
| K7 | 验收与运营 | Scanpy/CADD/WES/GWAS 试点；运行时监控、审计报表、回滚 | 三个代表性工具族通过；B4 仍 pre-research |

## 12. 总体验收

```text
代码、参数、结果都可以提交并审计
Agent 不能自批
ToolContract 一次巡查后复用
参数变化形成 PlanRevision，不修改原 run
代码变化形成新 ToolRelease，旧 validation 失效
docs 与 literature 分域
critical 参数有来源和人工 gate
L3 需要 promotion
所有审批有 submitted_by/reviewed_by/approved_by/decision/evidence
```

## 13. 不做什么

```text
不做所有生物工具的统一参数语义
不为每个脚本写一套审批/审计/UI
不让文献 RAG 覆盖当前代码行为
不让 AI 综述变成自证证据
不自动批准 critical/clinical 参数
不把 raw 数据默认上传
不把 B4 仪器电脑当成已接真实设备
不把真实 HPC 当成已验证
```

## 14. 下一步

```text
K0：本计划评审/冻结
K1：ToolContract 数据模型
K2：ToolInspector v0.1（Scanpy 文档 + 一个 CADD CLI 样例）
K3：复用路径
K4：接 S4.1 site job/signed bundle bridge
```

```text
先验证“Scanpy + CADD + 一个 WES/GWAS workflow”
再考虑 AF3 这类 GPU/模型权重/no-arbitration 的特殊 adapter
```
