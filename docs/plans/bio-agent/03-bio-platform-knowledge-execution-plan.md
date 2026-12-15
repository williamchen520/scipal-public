# Bio 工具契约、知识巡查、执行与审计平台计划书（v0.28）

> 日期：2026-12-15  
> 状态：in_progress；K0–K6.5 core done；K7 local scope in progress；external validation deferred  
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


### 3.6 失败与修复也要审计

```text
成功要审计
失败也要审计
修复过程更要审计
```

执行错误不是只有日志：

```text
incident
  -> 分类
  -> 重试 / DSH 修复 / 人工处理
  -> 新 ToolRelease / PlanRevision
  -> human review
  -> 新 run
  -> incident closure
```

DSH 可以诊断和修复，但不能批准自己的修复，也不能直接覆盖生产代码或旧 ToolRelease。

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
| ExecutionIncident | 执行失败、错误分类、重试/修复入口 |
| RepairRecord | 诊断、修复、测试、审批、重跑和关闭记录 |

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

## 10.5 失败与修复审计（K6.5）

### 10.5.1 错误分类

| 类型 | 例子 | 处理 |
|---|---|---|
| 输入/契约错误 | 参数不在范围、缺失必需参数、schema 不匹配 | 不执行；回到 PlanRevision |
| 准入错误 | ToolRelease 未批准、data locality、promotion 缺失 | 阻止；修齐后重试 |
| 临时基础设施错误 | 调度排队失败、lease 过期、临时节点不可用 | 同 code / 同 params 自动重试，记录 attempt |
| 资源错误 | OOM、超时 | 按策略重试/换资源；不得静默改参数 |
| 确定性代码错误 | 代码 bug、依赖缺失、输出格式错误 | 停止；DSH 修复新代码 |
| 数据错误 | 输入损坏、hash 不匹配、参考库缺失 | 停止；修数据/资产 |
| 结果/QC 错误 | 指标不达标、结果异常 | 进入结果 review/仲裁 |
| 测试失败 | L1/L2 validation 失败 | 记录失败证据；禁止 promotion |
| 未知错误 | 无法分类 | fail-closed，人工 triage |

规则：

```text
临时错误：可 retry，但同 code / 同 params
确定性错误：不能原地重试掩盖
未知错误：停止并转人工
```

### 10.5.2 ExecutionIncident

```text
incident_id
workspace_id
case_id
run_id
step_id
phase
error_code / error_class
retryable
message
log_refs / artifact_refs
tool_release_id / code_digest / contract_hash
plan_hash / params_hash
site_id / scheduler_job_id
attempt
detected_by / detected_at
status
```

### 10.5.3 RepairRecord

```text
repair_id
incident_id
repair_type:
  transient_retry
  param_fix
  code_fix
  reference_fix
  data_fix
  infrastructure_fix
diagnosis / root_cause
evidence_refs
proposed_by / proposed_at
patch_ref / code_derivation_id
parameter_diff
tests_run / test_results
reviewed_by / approved_by
new_tool_release_id / new_plan_hash
resume_from_checkpoint
rerun_run_id
resolution
closed_by / closed_at
```

### 10.5.4 DSH 修复流程

```text
执行失败
  -> Incident
  -> 分类
  -> DSH 读取脱敏上下文
  -> 诊断 + 修复提案
  -> CodeWorkspace / CodeDerivation / PlanRevision
  -> tests
  -> ToolRelease draft 或参数修订
  -> human review / approve
  -> 从 checkpoint 恢复或重跑受影响节点
  -> validation / run
  -> 关闭 incident
```

DSH 可以做：

```text
诊断 / 写修复代码 / 生成测试 / 提交 Derivation / 提交修复计划
```

DSH 不可以做：

```text
批准自己的修复
直接修改生产代码
覆盖旧 ToolRelease
绕过 human gate
```

### 10.5.5 重试和修复边界

```text
临时基础设施错误：
  -> 同 code / 同 params 自动重试
  -> 记录每次 attempt
  -> 超过阈值转 Incident

参数错误：
  -> 新 PlanRevision
  -> 新 gate
  -> checkpoint branch

代码错误：
  -> CodeDerivation / new ToolRelease
  -> 新 validation
  -> 从 checkpoint/resume 或重跑受影响节点

参考数据/模型权重错误：
  -> 新 DataAsset / reference snapshot
  -> 新 sampling / validation
  -> 必要时重新巡查 ToolContract
```

### 10.5.6 关闭条件

Incident 只有在以下条件满足后才能关闭：

```text
根因已记录
修复已提交并经过 review/approve
受影响节点已重跑或从 checkpoint 恢复
新 validation/结果证据已记录
旧 run / 旧错误 / 旧 code 未被删除
```

### 10.5.7 UI

```text
错误卡片：
  error_code / phase / retryable / 影响节点 / checkpoint

修复卡片：
  诊断 / 修改 / diff / tests / reviewer / approver
  新 ToolRelease / 新 PlanRevision / 新 run
```

用户看到的错误：

```text
error_code
human-readable message
retryable
next action
```

不显示未经处理的 stack trace。

### 10.5.8 ToolContract 反馈

```text
incident
  -> known_issues
  -> failure_modes
  -> recommended_checks
  -> new ToolContract revision
```

不能静默修改当前 approved ToolContract；影响 code/params/reference/criticality 时必须新版本、重新验证。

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
| K6.5 | 失败与修复审计（插入 K6/K7 之间） | Incident/RepairRecord；错误分类/retry；DSH 修复；human review；checkpoint 恢复；incident closure | 失败、修复、审批、重跑可追溯；旧 run 不丢失 |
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
失败有 incident / 错误分类 / attempt 记录
修复有 diagnosis / diff / tests / review / new version
incident closure 必须关联成功 rerun 或明确关闭理由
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
不静默 retry 确定性错误
不原地修改生产代码
不让 DSH 自批修复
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

---

## 15. K1 完成（2026-12-15）

```text
deploy/sql/122_bio_tool_contracts.sql
services/runtime/tool_contracts.py
services/experiments/tool_registry.py
services/runtime/tool_releases.py
routes/bio.py
tests/test_bio_tool_contracts_routes.py
```

能力：

```text
ToolContract:
  contract_id / tool_id / tool_version / contract_hash
  draft -> in_review -> approved -> deprecated
  code_digest / image_digest / contract_json / approved_by
  human approve；deprecate

ToolRelease 绑定：
  contract_id / contract_hash 写入 experiment_tools
```

真实 DB smoke：

```text
contract: tc_3e75e171f66c4195
hash: sha256:391efbe7...
status: approved
ToolRelease: scanpy-contract-demo
contract binding: ok
```

K1 状态：done；K2 ToolInspector v0.1 未开始。


---

## 16. K2.0 完成（2026-12-15）

```text
services/runtime/tool_inspector.py
routes/bio.py
tests/test_tool_inspector.py
```

能力：

```text
argparse / CLI help / JSON Schema / Nextflow params 提取
RagEvidenceResolver：
  doc_search 与 evidence_search 分开调用
  不合并文档与文献分数
ParameterCandidate + docs/literature evidence
参数冲突标记
ToolContractDraft（requires_human_review）
POST /api/bio/tool-contracts/inspect
```

测试：

```text
K2.0 tests: 5 tests OK
```

S2/K2 边界：

```text
K2.0 done：确定性提取 + RAG 证据接口 + draft
K2.1 next：Scanpy/CADD 正式文档语料入库和真实 RAG 证据链
K3：draft -> human review -> ToolContract approved
```


---

## 17. K2.1 Scanpy 文档入库（2026-12-15）

```text
docs_rag/schema.sql / migrations/001_tool_docs.sql
docs_rag/ingest.py
docs_rag/search.py / api.py
services/rag_control/gateway.py
services/runtime/tool_inspector.py
```

能力：

```text
docs_rag 元数据：
  source_kind / tool_id / tool_version / doc_version / source_url / source_sha256 / license

docs_search 过滤：
  source_kind=tool_doc
  tool_id / tool_version

ToolInspector 只查询 tool_doc 文档，不再混入 internal_doc
文献仍走 evidence_search，独立返回
```

实际入库：

```text
Scanpy API reference (1.12.6 docstrings)
docs=10 chunks=40 dim=512
```

实际查询：

```text
source_kind=tool_doc, tool_id=scanpy, tool_version=1.12.6
返回 scanpy_pp_filter_cells / highly_variable_genes / tl_leiden 等
```

限制：

```text
CADD 官方文档尚未入库
本地 literature provider 缺 SCIPAL_INTERNAL_TOKEN，literature 查询记录为 evidence_errors
docs API 5011 需要重启以加载新的 filters 支持（当前代码已更新）
```

K2.1 状态：Scanpy 文档入库完成；CADD 文档和 K3 review/reuse 未开始。


---

## 18. K2.2 CADD 文档入库（2026-12-15）

```text
docs_rag 工具文档域：tool_id=CADD, tool_version=1.7.3
source_kind=tool_doc
source_url=https://github.com/kircherlab/CADD-scripts
license=CADD non-commercial
```

实际入库：

```text
docs=2 chunks=2
cadd_running.md
cadd_versions.md
```

覆盖的参数/约束：

```text
-g genome build (GRCh37/GRCh38, default GRCh38)
-v CADD version (deprecated since v1.6)
-a fully annotated output
-o output path
input VCF/VCF.gz
ESMbatchsize default 1 (GPU/memory tuning)
offline install: 100GB-1TB disk, >=12GB RAM
CADD v1.7 vs v1.6 compatibility
non-commercial license
```

实际查询：

```text
filters: source_kind=tool_doc, tool_id=CADD, tool_version=1.7.3
返回: cadd_running, cadd_versions
source_url 和 license 随结果返回
```

K2.2 状态：done；K2.3 literature provider 配置 / 真实文献证据未完成。


---

## 19. RAG 引擎决策纠正（D-RAG-001）

纠正文书：`03a-rag-engine-decision-correction.md` / `.json`

决策：

```text
共用文献 RAG 的建库逻辑和检索引擎代码
但 tool_docs 与 literature 是独立 RagInstance
独立 DB / schema / tables / index / provider / route
独立建库链路 / 检索链路 / 生成链路
```

不允许：

```text
一个服务两个 collection
一个数据库 source_kind 过滤代替独立实例
共享 vector 表 / embedding 表 / 生成状态
跨实例查询 / 合并分数
```

当前判定：

```text
当前 K2.1/K2.2 的 docs_rag 实现是原型
需要返工为共享 RagEngine 的独立 tool_docs 实例
Scanpy/CADD 文档需要重新入库
```

下一步：

```text
K2.1R 抽取共享 RagEngine
K2.2R 创建独立 tool_docs instance
K2.3R 重新入库 Scanpy/CADD
K2.4 ToolInspector 接入独立 tool_docs provider
K3 human review / approved ToolContract
```


---

## 20. K2.1R 首段：RAG 引擎实例配置（2026-12-15）

```text
services/rag_engine/config.py
services/search/pg_fts.py
services/search/pg_vector.py
services/search/pg_paragraph_retriever.py
tests/test_rag_engine_config.py
```

完成：

```text
RagTables / RagInstanceConfig
literature_config() 保持现有默认行为
tool_docs_config() 使用独立 dsn_env / schema / tables / provider / route
PGParagraphFTS / PGVectorParagraphSearch / PGParagraphRetriever 可注入 tables
```

未完成：

```text
tool_docs 独立数据库/schema 尚未创建
tool_docs 建库和 ingest 未迁移到共享引擎
ToolInspector 尚未切换到 tool_docs provider
Scanpy/CADD 尚未重新入库
```

测试：

```text
RAG config tests: 4 tests OK
PG FTS/retriever/vector regressions: 21 tests OK
```

K2.1R 状态：首段完成，仍需 K2.2R 建独立 tool_docs 实例。


---

## 21. K2.2R/K2.3R 独立 tool_docs 实例（2026-12-15）

```text
deploy/tool_docs/schema.sql
services/rag_engine/tool_docs.py
scripts/ingest_tool_docs.py
tests/test_rag_engine_tool_docs.py
```

数据库与隔离：

```text
database: scipal_tool_docs
schema: tool_docs
tables:
  tool_documents
  tool_doc_paragraphs
  tool_doc_paragraph_embeddings

DSN env: SCIPAL_TOOL_DOCS_DSN
provider: tool_docs
route: doc_search
```

共享引擎：

```text
services.search.chunker.Chunker
services.search.pg_fts / pg_vector / pg_paragraph_retriever
embedding: bge-base-en-v1.5 (768 dim)
```

实际入库：

```text
Scanpy 1.12.6: 10 docs
CADD 1.7.3:    2 docs
documents:     12
chunks:        14
vectors:       14
```

实际独立检索：

```text
ToolDocsEngine.search('scanpy max_genes filter cells', tool_id='scanpy')
返回 scanpy_pp_filter_cells / filter_genes / highly_variable_genes
不读取文献库，不读取 scipal_docs
```

K2.2R/K2.3R 状态：done；K2.4 ToolInspector 切到独立 tool_docs provider 未完成。


---

## 22. K2.4 ToolInspector 切换独立 tool_docs provider（2026-12-15）

```text
services/rag_engine/provider.py
services/rag_control/manifests/tool_docs.json
services/rag_control/gateway.py
services/runtime/tool_inspector.py
tests/test_tool_docs_provider.py
```

路由：

```text
ToolInspector
  -> RagEvidenceResolver
  -> gateway capability tool_doc_search
  -> provider tool_docs (port 5012)
  -> scipal_tool_docs.tool_docs
```

旧链路：

```text
ToolInspector 不再调用 docs_rag 的 doc_search
docs_rag 继续仅作为 internal docs / 旧原型
```

实际 smoke：

```text
provider seeded (rag_providers)
独立 provider HTTP /search 200
ToolInspector max_genes -> 5 tool_doc evidence
ToolInspector min_genes -> 5 tool_doc evidence
evidence ref = scanpy_pp_filter_cells.md
literature 仍因 SCIPAL_INTERNAL_TOKEN 缺失报 evidence_errors
```

K2.4 状态：done；K3 human review / approved ToolContract next。


---

## 23. K3 冻结与复用（2026-12-15）

```text
services/runtime/tool_contracts.py
services/runtime/tool_releases.py
services/experiments/bio_runs.py
tests/test_tool_contract_reuse.py
```

能力：

```text
ToolContractRegistry.resolve_for_run
  -> 依据 tool.contract_id + tool.contract_hash 查 approved contract
  -> 校验 contract_hash
  -> 校验 run parameters 类型 / enum / range / unknown
  -> 返回冻结契约

ToolReleaseRegistry
  -> 绑定的 contract 必须 approved
  -> contract_hash 必须匹配

create_bio_run
  -> 不再调用 ToolInspector
  -> planned_json 记录 tool_contract (contract_id/hash/critical_parameters)
```

真实 DB smoke：

```text
contract: tc_fdcd4d89273a43d3
hash: sha256:192df5d7...
status: approved
run: bio_417641f4165843d5
planned_json.tool_contract:
  contract_id: tc_fdcd4d89273a43d3
  contract_hash: sha256:192df5d7...
  critical_parameters: [max_genes]
invalid parameter:
  max_genes=0 -> parameter_range
```

K3 状态：done；K4 Adapter / site/HPC next。


---

## 24. K4 首段：Adapter 选择与签名 site bundle（2026-12-15）

```text
services/runtime/tool_adapters.py
services/runtime/site_contract_bridge.py
tests/test_tool_adapters.py
tests/test_site_contract_bridge.py
```

完成：

```text
approved ToolContract -> adapter plan
  nextflow: engine_ref + container_image 检查
  python:   entrypoint 检查
  cli:      entrypoint 检查
  contract_hash 重新校验
  critical_parameters / gate_policy 带入计划
```

```text
signed site bundle
  -> bundle 增加 tool_contract
  -> contract_id / contract_hash / critical_parameters
  -> SiteJobRegistry.enqueue
  -> outbound SiteRunnerClient 可 claim
```

未完成：

```text
CLI/Python/Nextflow 真正执行 adapter
S4.1 Scanpy HPC step runner 接入 outbound SiteRunnerClient
SiteRunner 在本地校验 tool_contract 的规则
真实集群/quota/bind mounts
```

K4 状态：in progress；K4 验收中的“本地与 fake scheduler 可执行同一契约”尚未完成。


---

## 25. K4.4 S4.1 signed bundle -> outbound client -> Scanpy HPC step（2026-12-15）

```text
services/runtime/scanpy_step_site_runner.py
tests/test_scanpy_step_site_runner.py
```

桥接：

```text
ToolContract (approved)
  -> build_signed_contract_bundle
  -> SiteJob (signed)
  -> SiteRunnerClient.claim_once
  -> SiteRunner.verify
  -> ScanpyStepSiteRunner (BioRunnerPort adapter)
  -> ScanpyHpcStepRunner
  -> HpcScheduler (fake scheduler in test)
  -> RunResult / metrics
```

安全边界：

```text
bundle 仍由 SiteRunner 验签
site allowlist / data class / read-only mount 保持有效
ScanpyStepSiteRunner 可配置 allowed_input_roots
step 参数通过 RunRequest.parameters 传递：
  step_id / input_path / node_id / data_path / step_params
```

测试：

```text
test_signed_bundle_runs_scanpy_step_on_outbound_client
test_step_runner_requires_step_context
```

K4.4 状态：done；K4.3 CLI/Python/Nextflow 实际 adapter execution 仍未完成。


---

## 26. K4.3 本地 CLI/Python adapter 执行（2026-12-15）

```text
services/runtime/entrypoint_runner.py
services/runtime/tool_adapters.py
tests/test_entrypoint_runner.py
```

能力：

```text
approved adapter plan
  -> build_adapter_runner
  -> nextflow: NextflowBioRunner
  -> python:   EntrypointBioRunner([python, entrypoint, --params-file])
  -> cli:      EntrypointBioRunner([entrypoint, --params-file])
```

边界：

```text
不使用 shell 字符串
entrypoint 是显式 argv
参数通过 params.json 文件传递
子进程 job 目录持久化
result.json 提供 status / actual / metrics / artifact_refs
```

测试：

```text
3 entrypoint tests OK
K4 adapter/site/hpc tests OK
```

K4 状态：done；K5 validation / promotion next。真实集群、quota、bind mounts 和真实工具二进制仍需部署验收。


---

## 27. K5.1 Contract-aware validation / L3 promotion（2026-12-15）

```text
deploy/sql/123_bio_validation_contract.sql
services/runtime/validation_policy.py
services/runtime/bio_validation.py
services/experiments/bio_runs.py
tests/test_validation_contract.py
```

能力：

```text
run planned_json.tool_contract
  -> ValidationRecord.contract_id / contract_hash

L3 准入：
  approved L2 validation
  code_digest match
  plan_hash match
  sampling_manifest match
  contract_id / contract_hash match
```

验证：

```text
K5 validation policy tests: 2 tests OK
```

K5.1 状态：done；K5.2 sensitivity / multi-tool validation next。


---

## 28. K5.2 Sensitivity / multi-tool validation identity（2026-12-15）

```text
deploy/sql/124_bio_validation_tool_sensitivity.sql
services/runtime/validation_sensitivity.py
services/runtime/bio_validation.py
services/runtime/validation_policy.py
services/experiments/bio_runs.py
tests/test_validation_sensitivity.py
```

能力：

```text
validation.tool_id / tool_version
validation.sensitivity_json

L1 sensitivity:
  parameter
  baseline_value / variant_value
  baseline_metrics / variant_metrics
  changed_metrics
  result_sensitive

L3 promotion:
  tool_id / tool_version 也必须匹配（有值时）
```

真实 smoke：

```text
validation: val_fc66e167d8ed4fe3
tier: L2
tool_id: scanpy-pbmc3k
tool_version: 0.1.0
sensitivity:
  max_genes 200 -> 300
  changed_metrics: [n_obs]
  result_sensitive: true
```

K5.2 状态：done；多工具族真实 workflow 验证仍未执行。


---

## 29. K6.1 Computed evidence provenance（2026-12-15）

```text
services/runtime/bio_evidence.py
tests/test_bio_evidence.py
```

computed evidence 现在包含：

```text
run_id / artifact_id / artifact_sha256 / metric / value
tool_id / tool_version
code_digest / plan_hash
validation_id / validation_tier / sampling_manifest_id
contract_id / contract_hash
site_id / code_derivation_id / workflow_contract_hash
literature_refs / guideline_refs（调用方传入时）
```

用途：

```text
computed evidence 可回溯到 approved ToolContract 和 validation/promotion
claim 审查时能区分 computed source 与 literature source
不新建第二套 evidence / claim
```

K6.1 状态：done；K6.2 文献/综述证据关联与 K6.5 incident/repair audit 未完成。


---

## 30. K6.5 ExecutionIncident / RepairRecord（2026-12-15）

```text
deploy/sql/125_bio_incidents_repairs.sql
services/runtime/bio_incidents.py
routes/bio.py
tests/test_bio_incidents.py
```

能力：

```text
ExecutionIncident:
  error_code -> error_class / retryable
  run/step/run refs, code/plan/contract/site/attempt
  status: open / triage / repair_proposed / repair_approved / closed

RepairRecord:
  diagnosis / root_cause / repair_type
  tests_run / test_results
  proposed_by / reviewed_by / approved_by
  approved -> incident closure
```

API：

```text
POST /api/bio/incidents
GET  /api/bio/incidents/<incident_id>
POST /api/bio/incidents/<incident_id>/repairs
POST /api/bio/repairs/<repair_id>/approve   (human action)
POST /api/bio/incidents/<incident_id>/close (human action)
```

真实 DB smoke：

```text
incident inc_1fff3ed960f14396
  error_class=transient_infrastructure retryable=true
repair rep_b36260e98f5b413d
  approved
incident closed
```

K6.5 状态：partial；手工 incident/repair/approval/closure 已通；自动捕获 run failure、worker retry 与 checkpoint 恢复联动尚未接入。


---

## 31. K6.5 自动失败捕获（2026-12-15）

```text
services/runtime/bio_incidents.py
services/runtime/run_worker.py
services/runtime/bio_steps.py
tests/test_bio_incidents.py
```

自动登记：

```text
run 状态 failed -> ExecutionIncident
worker 最终失败 -> ExecutionIncident (worker_error)
step fail -> ExecutionIncident (step/error_code)
incident_id 由 run_id / step_id / error_code / attempt 派生
重复失败不重复创建
```

真实 DB smoke：

```text
run bio_e381636f3cd8460a failed
incident inc_auto_1d40d476ddb8ef49
  error_class=deterministic_code retryable=false
```

边界：

```text
旧 run / 旧错误 / 旧 code 不删除
incident 自动捕获不改变 worker retry 状态机
自动从 checkpoint 恢复尚未接入
```

K6.5 状态：partial；自动失败捕获完成，checkpoint 自动恢复 pending。


---

## 32. K6.2 Literature / guideline evidence association（2026-12-15）

```text
services/runtime/bio_evidence.py
tests/test_bio_evidence.py
```

行为：

```text
computed evidence -> claim (source_type=computed)
literature/guideline refs -> pg_write.add_evidence (source_type=literature)
```

- computed 与 literature 分开写入同一 claim evidence 表
- literature ref 必须有 sentence_id
- relation / rationale / strength / corpus_snapshot 可分别指定
- 仍不做 claim 自动接受；正式 gate 不变

K6.2 状态：done；K6.5 checkpoint 自动恢复未完成。


---

## 33. K6.5 checkpoint resume（2026-12-15）

```text
services/runtime/bio_incidents.py
routes/bio.py
tests/test_bio_incidents.py
```

API：

```text
POST /api/bio/incidents/<incident_id>/resume  (human action)
```

规则：

```text
必须有 approved repair
resume_from_checkpoint 显式指定，或取该 run 最新 checkpoint
调用 BioStepRegistry.create_branch 生成新 run
旧 run 不被覆盖
新 run 记录 base_checkpoint_id
incident 仍保持未关闭，需 rerun completed 或明确 closure_reason
```

真实 DB smoke：

```text
incident inc_12d89d8f92744fa3
repair rep_60c39cfa61234e2a
new_run bio_beae920c1f7c4b41
base_checkpoint ckpt_a358a9a0fbfe4a4b
```

K6.5 状态：自动失败捕获 + checkpoint resume done；worker 自动从 checkpoint 恢复（无需人工触发）仍未实现。


---

## 34. K7.1 Platform readiness / audit summary（2026-12-15）

```text
services/runtime/platform_readiness.py
routes/bio.py
tests/test_platform_readiness.py
```

API：

```text
GET /api/bio/platform/readiness
```

检查：

```text
approved ToolContract
approved ToolRelease
approved L2 validation
multi-tool validation coverage
tool_docs provider
literature provider + SCIPAL_INTERNAL_TOKEN
open incidents
```

明确限制：

```text
b4_instrument = pre_research
real_hpc_cluster = not_validated
real_cadd_binary = not_validated
```

真实 DB snapshot：

```text
status: not_ready
contract_approved: 2
release_approved: 0
validation_l2_approved: 1
validation_l2_tool_count: 1
incidents_open: 2
blockers:
  approved_tool_release
  multi_tool_validation
  tool_docs_provider
  literature_provider
  no_open_incidents
```

K7.1 状态：done；K7 三个代表性工具族试点、真实 HPC 和 rollback 运营尚未完成。


---

## 35. K7.2 Retirement / rollback safety（2026-12-15）

```text
services/runtime/tool_contracts.py
services/runtime/tool_releases.py
routes/bio.py
tests/test_platform_rollback_ops.py
```

API：

```text
POST /api/bio/tool-contracts/<contract_id>/retire (human action)
POST /api/bio/tool-releases/<tool_id>/<version>/retire (human action)
```

规则：

```text
approved/deprecated contract -> retired
approved/draft release -> retired
retired release 不再 runnable
旧 run / 旧 validation / 旧 evidence 不删除
retire 不是删除，是回退与隔离
```

K7.2 状态：retire 操作 done；三个代表性工具族真实试点、真实 HPC、完整 rollback 流程仍未完成。


---

## 36. K6.5 Incident resume worker（2026-12-15）

```text
services/runtime/incident_worker.py
tests/test_incident_worker.py
```

规则：

```text
扫描 repair_approved 且 rerun_run_id 为空的 incident
只调用 approved repair 的 resume_incident
使用源 run owner 作为 user_id
生成新 run，不覆盖旧 run
失败记录 worker 结果，不关闭 incident
```

CLI：

```text
python -m services.runtime.incident_worker --once
```

K6.5 状态：自动失败捕获 + checkpoint resume + resume worker done；K7 三工具族真实试点/真实 HPC 仍 pending。


---

## 37. K7.3 Operational audit report（2026-12-15）

```text
services/runtime/platform_audit_report.py
routes/bio.py
tests/test_platform_audit_report.py
```

API：

```text
GET /api/bio/platform/audit-report?limit=10
```

内容：

```text
readiness summary
recent tool contracts
recent validations
recent incidents
recent repairs
recent runs
```

当前真实 DB snapshot：

```text
readiness: not_ready
tool_contracts: 2
validations: 2
incidents: 3
repairs: 2
runs: 3
```

K7.3 状态：审计报表 done；三工具族真实试点、真实 HPC 仍未完成。


---

## 38. K7.4 Provider health worker（2026-12-15）

```text
services/runtime/provider_health.py
routes/bio.py
tests/test_provider_health.py
```

API / CLI：

```text
POST /api/bio/platform/refresh-providers
python -m services.runtime.provider_health --once
```

能力：

```text
刷新 code / docs / literature / tool_docs 的 health
写回 rag_providers.status
供 readiness 使用最新状态
```

本地 smoke：

```text
docs: active
tool_docs: active
code: offline (local timeout)
literature: unknown (local SCIPAL_PG_CORPUS_DSN missing)
```

K7.4 状态：provider health worker done；真实工具族 / 真实 HPC 仍未完成。


---

## 39. K7.5 Scanpy process simulation（2026-12-15）

```text
deploy/sql/126_bio_incident_simulation.sql
services/runtime/bio_incidents.py
services/runtime/platform_readiness.py
```

`simulation` 显式标记 incident / repair：

```text
仿真 incident 不计入 readiness 的 open incident
旧 run / 旧错误不改
仿真结果不冒充 CADD/WES/GWAS 证据
```

实际执行：

```text
source run: bio_36b46a304829427d (Scanpy)
incident: inc_sim_scanpy_20261215
repair: rep_sim_scanpy_20261215
resumed run: bio_543ce84563ac43d5
incident: closed
repair: closed
simulation: true
```

rerun completion 为流程仿真，不是实际 CADD/WES/GWAS 验证。

产物：

```text
artifacts/scanpy-process-simulation-20261215.json
```

K7.5 状态：done（process simulation only）；真实工具族 / 真实 HPC 仍需外部运行时。


---

## 40. K7 scope split: local acceptance vs external validation（2026-12-15）

用户确认：CADD/WES/GWAS、真实 HPC/服务器、B4 仪器没有工具/数据/访问条件，本机无法验证。

readiness 现在分层：

```text
checks = 本地平台检查
blockers = 本地 blockers
external_requirements = 外部环境依赖
known_limits = 明确不能验证项
```

外部项：

```text
multi_tool_validation -> deferred_external
real_hpc_validation -> deferred_external
cadd_wes_gwas_pilots -> deferred_external
b4_instrument -> deferred_external
```

原则：

```text
外部验证不冒充本地失败
外部验证不冒充已通过
本地 readiness 仍如实报告本地 blockers
```

当前本地 blockers（需要真实 release 或人工/rerun）：

```text
approved_tool_release
no_open_incidents
（本地进程可能另有 literature token blocker）
```

K7 状态：本地平台能力验证为 in progress；外部工具族/真实 HPC 验收 deferred_external。

