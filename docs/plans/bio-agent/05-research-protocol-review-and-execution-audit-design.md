# 研究方案治理、审阅与执行编排——详细设计方案

> 日期：2026-12-15  
> 状态：design_only / 未实现 / 未接入任何医院、重通院或真实研究方案  
> 文档编号：05  
> 定位：临床转化场景下的“研究方案审查、修订、共识、定稿和任务执行审计”控制面。  
> 依赖：入职后与医院、重通院、伦理/IRB、数据治理、实验室和临床团队共同确认；当前阶段只做设计。

---

## 0. 一句话

```text
不是把实验方案当一个文件上传，
而是把“方案版本、各方意见、修改回应、共识决定、任务拆解、
AI 执行、生信/医学 Agent 执行、湿实验实际记录和结果”
全部变成可追溯的对象和审计事件。
```

这份方案解决的是 **04 数据访问与披露控制面之外的第二层问题**：

```text
04：研究方案被允许使用什么数据、谁能访问、什么能离开数据持有方
05：研究方案本身如何被多角色审阅、修订、定稿，
    再如何被安全拆解并分配给 AI、生信 Agent、医学 Agent 和湿实验执行
```

两者不能合并成一个 Case，也不能用同一个“approved”字段代替。

---

## 1. 与现有能力及 04 方案的边界

| 能力 | 处理对象 | 主要职责 | 不负责 |
|---|---|---|---|
| 文献 RAG | 公开论文、指南、综述 | 公开知识检索与引用 | 不读患者数据，不决定研究方案 |
| Bio 平台 | ToolContract、ToolRelease、BioRun、validation、incident、evidence | 受控计算和证据链 | 不拥有数据，不批准研究方案，不替代湿实验 |
| 实验室管理 Agent | 样本、试剂、仪器、LIMS 操作 | 记录实验室运行、样本和设备状态 | 不审研究方案，不替领导层批准，不替代操作者签名 |
| 04 数据访问与审计控制面 | DUA、consent、access lease、cohort、output release、disclosure | 数据权利、访问、计算和披露审计 | 不设计研究方案，不管理方案评审和任务编排 |
| 05 研究方案治理与执行编排控制面 | ResearchProtocol、review、consensus、task allocation、execution evidence | 方案审查、修订、定稿、拆解、执行审计 | 不集中原始数据，不替代 IRB/领导层/临床医生做决策 |
| 临床医生 | 患者临床解释和临床决策 | 医学责任 | 不由 AI/平台替代 |

### 1.1 当前 BioCase / TaskGraph 的边界

现有对象可以承载计算执行，但不足以承载方案审查：

```text
当前：BioCase -> TaskGraph -> BioRun -> Evidence / Report
需要：ResearchProtocol -> ProtocolVersion -> ReviewRound -> Consensus
       -> ApprovedProtocol -> WorkPackage / Task -> Assignment
       -> Computational / Medical / Wet-lab Execution
```

结论：

```text
Protocol 在 Case 之上
Case 是执行上下文，不是方案本身
TaskGraph 是执行拆解，不是方案审查
BioRun 是计算执行，不覆盖湿实验
```

### 1.2 现有可复用对象

```text
Human action / review / decision trace
ToolContract / ToolRelease / PlanRevision
BioRun / steps / checkpoints / incident / repair
Evidence / Claim / Review / Report
ExecutionSite / DataAsset
```

新增的对象不应复制这些能力，只补充“方案治理、任务合约、湿实验执行”这一层。

---

## 2. 端到端闭环

```mermaid
flowchart LR
    P[ProtocolOwner / PI] -->|draft + submit| R[ReviewRound]
    R -->|comments / conditions| P
    P -->|revision response + new version| R
    R -->|consensus| D[FinalDecision / Leadership]
    D -->|approve / condition / reject| F[ApprovedProtocolVersion]
    F -->|freeze + hash| O[AI Orchestrator]
    O -->|TaskAllocationProposal| A[Assignment Approval]
    A -->|computational| B[Bioinformatics Agent]
    A -->|medical| M[Medical Agent]
    A -->|wet lab| W[Wet-lab Operator / Lab Site]
    B --> E[Audit / Evidence]
    M --> E
    W --> E
    E --> C[Report / Decision / Closure]
```

这是两条不同的控制链：

```text
审查链：提交 -> 多角色审阅 -> 修改 -> 重新审阅 -> 共识 -> 定稿
执行链：定稿 -> 任务拆解 -> 分配 -> 执行 -> 结果 -> 证据 -> 报告
```

审查链的错误不能由执行链“自动补正”；执行链也不能在没有定稿的情况下开始。

---

## 3. 参与方与权责

### 3.1 角色

```text
方案负责人 / PI
  起草研究方案，回应审阅意见，提交新版本，承担科学和方案责任。

审阅角色（按研究类型启用）
  科学审阅：假设、终点、对照、样本量、统计方案
  医学审阅：临床设计、医学合理性、研究解释
  伦理 / IRB：consent、风险、受试者保护、对外披露
  数据治理 / 法务：DUA、数据使用、隐私、跨机构访问
  实验室负责人：湿实验可行性、样本、试剂、仪器、QC
  生物信息负责人：代码、参数、数据、流程和质量
  统计负责人：样本量、检验、偏差、分析计划

最终决策者 / 领导层
  在授权范围内批准、条件批准、退回或否决；不能被 AI 替代。
  在方案审查阶段可以提出审计/审阅意见和修改建议，但其意见也要进入 ReviewComment，
  不能只记录最终批准。
  领导层批准不等于伦理批准、数据治理批准或临床决策。

AI 编排器
  拆解工作包、提出任务分配、汇总意见、发现缺口、检查依赖；
  不能批准方案、不能改定稿范围、不能替代任何人签字。

生信 Agent
  运行 approved ToolContract / ToolRelease / plan；
  不能自批参数、不能自判结果有效、不能改研究方案。

医学 Agent
  产出研究级医学解释、证据摘要或审阅建议；
  不能替代临床医生、不能生成临床诊断或治疗决定。

湿实验人员 / 实验室 site
  按 approved SOP 实施、记录实际步骤、偏差和结果；
  AI 不能伪造湿实验发生的事实。

平台运营方
  版本、锁定、门禁、证据和审计；
  不决定科学、伦理、临床或领导层审批。
```

### 3.2 权责矩阵

| 决策 | 主要批准方 | 执行 / 记录方 | 不能被谁替代 |
|---|---|---|---|
| 研究方案提交 | 方案负责人 | 方案负责人 | 平台不能自动生成正式方案 |
| 方案审阅与意见 | 相应审阅角色 | 审阅者 | AI 只能辅助汇总，不能成为审阅者 |
| 研究方案修改 | 方案负责人 | 方案负责人 / 研究团队 | AI 不能擅自修改已批准范围 |
| 领导层共识 | 领导层 / 授权决策者 | 治理记录 | AI 不能“形成共识” |
| 最终批准 | 最终决策者 + 必要审阅方 | 平台记录 | 不能只用一个布尔值抹掉条件/少数意见 |
| 研究方案冻结 | 平台 / 治理记录 | 平台 | 定稿后不能被静默修改 |
| AI 任务拆解 | AI 编排器提出 | 平台审计 | 不能改变方案范围 |
| 新选择/新参数的分配 | 方案负责人 / 授权审阅人 | PI / 方案负责人 | 不能由 AI 自行决定 |
| 生信计算执行 | 已批准的 ToolContract / ToolRelease | 生信 Agent / site | Agent 不能自批或自改参数 |
| 医学研究解释 | 医学审阅者 / 临床负责人 | 医学 Agent + 人工复核 | 不能替代临床医生 |
| 湿实验执行 | 实验室负责人 + 操作者 | 湿实验人员 | Agent 不能代替真实操作 |
| 湿实验偏差 | 实验室负责人 / 研究团队 | 湿实验人员 + 审阅 | 不能伪装成普通 tool_error |
| 报告签字 | 授权签字人 | 研究团队 + 平台 | 平台不能自动签临床/研究结论 |

### 3.3 必须保留的边界

```text
AI / Agent 是执行者、提议者和审计对象，不是审批者。
领导层共识、伦理批准、数据治理批准、临床决策分别是不同权力。
领导层批准不能替代 IRB/伦理、DUA、数据治理和临床医生。
方案负责人、审阅者、执行者、结果接受者必须有不同记录。
研究用途和临床用途必须分开。
```

---

## 4. 核心对象

### 4.1 ResearchProtocol

研究方案顶层对象：

```text
protocol_id
title
protocol_owner
study_type
disease_area
research_question
status
current_version
created_at
```

### 4.2 ProtocolVersion

每个修改都是新版本，旧版本不可变：

```text
protocol_version_id
protocol_id
version
parent_version
sections
data_requirements
consent_scope_refs
site_requirements
analysis_plan
wet_lab_plan_refs
version_hash
submitted_by
submitted_at
```

### 4.3 ProtocolSection

供评论精确定位：

```text
section_id
protocol_version_id
section_type
title
content
content_hash
```

典型 section：

```text
background
hypothesis
objectives
endpoints
inclusion_exclusion
sample_size / power
data_plan
analysis_plan
medical_plan
wet_lab_plan
ethics / consent
risks
timeline
roles
```

### 4.4 ReviewRound

```text
review_round_id
protocol_version_id
required_reviewers
invited_at
due_at
status
```

### 4.5 ReviewComment

```text
comment_id
review_round_id
protocol_version_id
section_id
author
role
severity
blocking
comment
suggested_change
status: open / resolved / accepted / rejected
```

### 4.6 RevisionResponse

```text
response_id
comment_id
from_version
to_version
response
change_ref
responder
created_at
```

### 4.7 ConsensusDecision / Approval

```text
decision_id
protocol_version_id
decision: approve / approve_with_conditions / reject
conditions
dissent
open_issues
decided_by
decided_at
decision_hash
```

必须记录条件、反对意见和未解决问题；不能只保存 `approved=true`。

### 4.8 ApprovedProtocolVersion

```text
approved_protocol_id
protocol_id
protocol_version_id
protocol_hash
approved_by
approved_at
conditions
dissent
status: frozen
```

所有任务分配、代码执行、医学 Agent 输出和湿实验 SOP 必须引用这个 hash。

### 4.9 Amendment

```text
amendment_id
from_protocol_version
to_protocol_version
reason
affected_sections
required_reviewers
status
```

执行期间修改方案必须重新进入受影响部分的审阅；原版本与旧执行结果保留。

### 4.10 WorkPackage / Task / TaskAssignment

```text
WorkPackage
  package_id
  approved_protocol_hash
  title
  goal
  dependencies
  acceptance_criteria

Task
  task_id
  work_package_id
  task_type: computational / medical / wet_lab / review
  input_refs
  output_requirements
  required_contract_or_sop
  acceptance_criteria

TaskAssignment
  assignment_id
  task_id
  assigned_to
  assignment_type: agent / medical_agent / wet_lab_site / human
  approved_by
  assigned_at
  status
```

### 4.11 Wet-lab objects

```text
WetLabProtocol / SOP
  sop_id
  version
  approved_by
  steps
  materials
  equipment
  acceptance_criteria

BenchExecution
  bench_execution_id
  task_id
  site_id
  operator
  started_at / finished_at

BenchStep / BenchRecord
  actual_step
  planned_step
  reagent / lot / expiry
  instrument / calibration
  sample_id / chain_of_custody
  raw_file_refs / hashes
  result
  deviation_refs

WetLabDeviation
  deviation_id
  bench_execution_id
  planned_vs_actual
  severity
  impact
  resolution
  reviewed_by

WetLabResult
  result_id
  bench_execution_id
  qc
  result
  raw_data_refs
  accepted_by
```

湿实验必须有“计划 vs 实际”的对比；不能只留下最终结果。

### 4.12 Medical Agent 输出

```text
medical_analysis_id
task_id
approved_protocol_hash
input_evidence_refs
medical_interpretation
uncertainty
reviewed_by
clinical_use_allowed: false (research use default)
```

医学 Agent 的输出是研究级解释或审阅建议；进入临床决策前必须有合法临床流程和医生签字。

---

## 5. 审阅与修订状态机

```text
draft
  -> submitted
  -> in_review
  -> revision_requested
  -> revised
  -> in_review
  -> consensus
  -> approved
  -> frozen
  -> executing
  -> completed
  -> closed
```

任何阶段都可以：

```text
withdrawn
rejected
returned_for_revision
```

规则：

```text
1. 只有新版本能回应审阅意见；旧版本不可变。
2. 评论、回应、决策都绑定具体 protocol_version_id。
3. 未关闭的 blocking comment 阻止进入 frozen。
4. 领导层同意不等于解决所有技术/伦理/数据争议。
5. 执行中改变方案 -> Amendment -> 受影响审阅 -> 新冻结版本。
6. 旧版本、旧评论、旧执行结果全部保留。
7. 最终决策者/领导层在定稿前提出的审计建议和修改建议也作为 ReviewComment；
   最终批准不能跳过未关闭的 blocking comment。
```

---

## 6. AI 编排与任务分配

关于多个可并行子任务、依赖 DAG、独立任务并发和多个仲裁对象，见第 17 节。

### 6.1 AI 能做什么

```text
读取 ApprovedProtocolVersion
生成 WorkPackage / Task / dependency 草案
按任务类型路由到：
  computational
  medical
  wet_lab
检查缺项、依赖冲突、未分配的必需角色
汇总审阅意见和未解决项
```

### 6.2 AI 不能做什么

```text
不能批准研究方案
不能修改已冻结的方案范围
不能把新决策伪装成“执行拆解”
不能把湿实验任务分配给无人执行的 Agent
不能让生信/医学 Agent 自批参数或结果
不能替领导层形成共识
不能替临床医生做临床结论
```

### 6.3 两种分配模式

**确定性拆解**

方案中已明确的子实验、工具、参数、站点，可以自动路由，但必须生成 `TaskAssignment` 审计事件。

**引入新选择**

AI 选择新队列、参数、工具、终点、湿实验站点、样本或医学解释规则时，必须：

```text
TaskAllocationProposal
  -> 方案负责人 / 授权审阅人批准
  -> 再进入执行
```

不能由 AI 自动改研究设计。

---

## 7. 三类执行模型

### 7.1 生信 Agent / computational task

复用现有 Bio 平台：

```text
TaskAssignment
  -> ToolContract
  -> ToolRelease
  -> PlanRevision
  -> BioRun
  -> steps / checkpoints
  -> computed evidence
  -> review / decision
```

审计字段：

```text
protocol_hash
task_id
tool_id / tool_version
contract_hash
plan_hash
code_digest
image_digest
params
input_data_assets / cohort manifests
site_id
run_id
step_id
checkpoint_id
output artifact hashes
metrics / QC
reviewer / error / repair
```

### 7.2 医学 Agent / medical task

```text
protocol_hash
task_id
evidence refs
medical interpretation
uncertainty
model / prompt / tool version
human reviewer
research_use_only
```

医学 Agent 可辅助整理证据和提出审阅意见，但不能替代临床医生，也不能直接生成临床治疗建议。

### 7.3 湿实验 / wet-lab task

```text
ApprovedProtocolVersion
  -> WetLabProtocol / SOP version
  -> WetLabTask
  -> human operator / lab site
  -> BenchExecution / BenchStep / BenchRecord
  -> WetLabDeviation
  -> WetLabResult
  -> human review / acceptance
  -> Evidence
```

必须记录：

```text
谁执行
在哪执行
样本链
试剂/设备/校准
实际步骤与计划差异
原始数据 hash
QC
偏差
结果
谁接受
```

湿实验的偏差、操作错误、样本问题不能伪装成生信 run 的 `tool_error`。

---

## 8. 审计事件

```text
protocol_created
protocol_submitted
review_round_started
review_comment_added
review_comment_resolved
revision_submitted
protocol_version_created
protocol_consensus_recorded
protocol_approved / protocol_rejected
protocol_frozen
amendment_requested / amendment_approved
task_proposed
task_assignment_approved
task_dispatched
computation_started / checkpointed / completed / failed
medical_analysis_created / reviewed
wet_lab_sop_approved
bench_execution_started / step_recorded / completed
wet_lab_deviation_recorded / reviewed
wet_lab_result_accepted
evidence_linked
report_reviewed / signed
```

每条事件至少包含：

```text
event_id
event_type
actor
role
workspace
protocol_id / protocol_version_id / protocol_hash
review_round_id / comment_id
task_id / assignment_id
site_id
data_asset / cohort_refs
tool_id / contract_hash / code_digest / plan_hash
run_id / step_id / checkpoint_id
wet_lab_execution_id / bench_step_id
evidence_refs / output hashes
human_approval
timestamp
```

---

## 9. 失败分类与处置

```text
ProtocolReviewIssue
  -> 方案问题 / 审阅意见未关闭 / 意见冲突

ComputationalExecutionIncident
  -> 代码、参数、环境、资源、数据、QC 失败
  -> 现有 ExecutionIncident / RepairRecord

WetLabDeviation
  -> 实际步骤偏离、样本/试剂/设备问题
  -> 需要实验室负责人和方案负责人判断是否影响方案

MedicalReviewIncident
  -> 医学解释、证据不足、适用人群争议
  -> 医学审阅 / 临床负责人

DataGovernanceIncident
  -> consent、访问、传递、披露、隐私问题
  -> 医院 / 伦理 / 法务独立处置
```

这些不能合并为一个 `tool_error`。

---

## 10. 与 04 数据访问方案的关系

```text
05 的研究目的 / protocol
  -> 04 的 DataUseRequest / DUA / ConsentProjection
  -> AccessLease / CohortManifest
  -> 05 的 computational / medical / wet-lab task
  -> 04 的 OutputRelease / DisclosureRecord
```

数据访问不是方案执行的前置“可有可无”的步骤，而是执行任务的前置条件。没有合法数据访问 lease，计算任务不能启动；没有输出披露规则，结果不能离开数据持有方。

```text
05：为什么研究、研究什么方案、谁批准、怎么拆解、谁执行
04：方案被允许用什么数据、数据在哪里、什么能离开
```

---

## 11. 现有平台需要补的缺口

```text
1. ResearchProtocol / ProtocolVersion / ProtocolSection
2. ReviewRound / ReviewComment / RevisionResponse
3. ConsensusDecision / ApprovedProtocolVersion / Amendment
4. WorkPackage / Task / TaskAssignment / ExecutionPlan
   StudyExecutionGraph / TaskDependency / join / failure / selection policy
5. MedicalAgent output / research-only flag
6. WetLabProtocol / BenchExecution / BenchRecord / WetLabDeviation / WetLabResult
7. Protocol review events and multi-party authority records
8. Protocol execution link to 04 data access and Bio computation
```

现有可复用：

```text
HumanAction
ToolContract / ToolRelease
BioCase / TaskGraph / BioRun
Incident / Repair / Checkpoint
Evidence / Claim / Review / Report
ExecutionSite / DataAsset
```

不新建第二套证据/仲裁；只扩展“研究方案治理”和执行对象。

---

## 12. 当前阶段明确不做

```text
不实现研究方案编辑/审阅系统
不实现 AI 自动分配正式任务
不接真实湿实验数据
不接医院真实临床数据
不创建真实方案批准
不替 IRB / 领导层 / 临床医生做决定
不声称 GCP / GLP / ISO / 临床合规已完成
```

具体实施需要入职后与重通院、医院、伦理、实验室、临床和质量/法务共同确认。

---

## 13. 推荐推进路径

```text
Phase 0：协议对象和权责设计评审
  ResearchProtocol / ReviewRound / Consensus / Approval
  先不接真实数据

Phase 1：研究方案只读审计
  人工提交方案，演示评论、修订、共识、定稿

Phase 2：计算任务编排
  定稿方案 -> WorkPackage -> 生信 Agent -> ToolContract/BioRun

Phase 3：医学任务与人工复核
  医学 Agent 输出 -> 医学审阅 -> 研究结论

Phase 4：湿实验执行接入
  SOP -> BenchExecution -> Deviation -> Result -> Evidence
```

---

## 14. 入职后需要确认的问题

```text
1. 谁拥有研究方案的最终批准权？
2. 领导层、PI、统计、临床、伦理、数据治理、实验室各自批准什么？
3. 哪些修改必须重新审阅？哪些只做执行记录？
4. AI 编排器能自动分配哪些任务？哪些必须人工批准？
5. 生信 Agent、医学 Agent、湿实验人员各自能做什么？
6. 湿实验执行记录如何采集？LIMS/ELN/仪器/纸质记录？
7. 湿实验偏差由谁确认？谁决定重跑或修方案？
8. 医学 Agent 的输出是否允许进入临床解释？谁复核？
9. 方案冻结后如何做 amendment？
10. 05 和 04 的 DUA/IRB/consent/输出披露如何联动？
```

---

## 15. 设计验收标准

```text
方案版本可追溯
每条意见能回到具体版本和章节
每次修改能回到对应意见
最终共识有条件、反对意见和签字人
定稿方案有 hash 且不可静默修改
任务分配能回到 protocol_hash
生信执行能回到 ToolContract / ToolRelease / Run
医学输出能回到证据和复核
湿实验记录能回到 SOP / 操作者 / 样本 / 仪器 / 偏差
所有失败可分类、可审计、可人工处置
AI 不能批准、不能伪造、不能自签
研究用途与临床用途明确分离
独立任务可以并行
依赖关系显式，不把研究任务压成一个顺序 TaskGraph
多个 ArbitrationCase 可以并发，不用一个大 case 覆盖所有子任务
互补任务不强行走二选一；替代方案 run 完再比较
join / failure / selection policy 可审计
```

---

## 16. 一句话总结

```text
05 不是“AI 分配任务”的方案，
而是“研究方案如何被治理、审查、修订、定稿，
再被安全执行并证明执行真实发生”的控制面。
```

它是临床转化从“研究工具”进入“可审计研究治理”的关键一层。

---

## 17. 并行子任务、依赖 DAG 与多个仲裁对象

### 17.1 这是一个上层执行图问题

一个 ApprovedProtocol 可能产生多个子实验，其中一部分互不依赖，可以并行执行。当前 Bio TaskGraph 描述的是一个计算流程内部的步骤依赖，不能直接等同于整个研究任务的执行图。

因此需要在 Bio TaskGraph 之上增加：

```text
StudyExecutionGraph
  WorkPackage
    Task
      depends_on
      join_policy
      failure_policy
      selection_policy
```

关系应为：

```text
ApprovedProtocolVersion
  -> StudyExecutionGraph
       -> WorkPackage
            -> Task(s)
                 -> TaskGraph / BioRun
                 -> MedicalAgent task
                 -> WetLabTask
```

`TaskGraph` 仍然是计算执行细节；`StudyExecutionGraph` 负责研究任务级的并行、汇合、替代方案和仲裁边界。

### 17.2 先区分互补任务和替代任务

互补任务：

```text
Task A：RNA-seq QC / 聚类
Task B：临床特征分析
Task C：影像或病理特征分析
```

它们可以并行，最终汇合：

```text
A、B、C 各自执行 -> Integration Task -> Report
```

不需要“A 和 B 二选一”的仲裁。

替代任务：

```text
Task A：流程 A 得到 marker 集合 A
Task B：流程 B 得到 marker 集合 B
```

它们是候选方案。应让 A、B 独立并行运行，全部完成后创建 `SelectionArbitrationCase`，由人选择、接受两者或标记不确定；未选择的结果保留。

```text
不能：A 跑完 -> 全局仲裁 -> B 才能开始
不能：A、B 都进同一个未区分 scope 的 ArbitrationCase
```

### 17.3 依赖和策略

TaskDependency 至少需要：

```text
task_id
depends_on: [task_id]
join_policy: all / any / quorum
failure_policy: block_dependents / continue_independent / retry_only
selection_policy: independent / alternative
required_by: [task_id]
```

建议语义：

```text
all     = 所有前置完成后可执行
any     = 任一前置完成后可执行
quorum  = 达到 N 个后可执行
```

示例：

```text
T1、T2 独立，depends_on = []
T3 depends_on = [T1, T2], join_policy = all
T4 alternative with T3, selection_policy = alternative
T5 depends_on = [T3, T4], selection_policy = alternative_choice
```

### 17.4 调度、并发和 fork-join

AI 编排器可生成 `StudyExecutionGraphDraft`：

```text
识别可并行的 Task
生成 depends_on
生成 WorkPackage
生成 join / failure / selection policy
```

执行计划经人工确认后，独立任务可以并行派发：

```text
TaskAssignment A -> BioRun A
TaskAssignment B -> BioRun B
TaskAssignment C -> MedicalAgent / WetLabTask
```

独立任务不得互相阻塞。只有明确依赖或 join policy 要求的汇合任务才等待。

资源层：

```text
每个 Task 独立 input manifest
每个 Task 独立 output namespace
每个 Task 独立 checkpoint
每个 Task 独立 idempotency key
只读数据可并发读
写同一路径/artifact 必须拒绝或分命名空间
site/HPC 统一 quota 调度
```

### 17.5 多个仲裁对象的边界

不是所有子任务都进入同一个仲裁：

```text
TaskResult A -> Validation / Review
TaskResult B -> Validation / Review
TaskResult C -> WetLabResult -> human review
```

只有需要选择或冲突时创建：

```text
ArbitrationCase
  scope = task_choice / method_comparison / result_conflict
  protocol_hash
  work_package_id
  candidate_refs: [result_A, result_B]
  criteria
  dependencies
```

多个 ArbitrationCase 可以同时存在：

```text
case A：流程 A vs 流程 B 的方法比较
case B：marker 结果冲突
case C：湿实验结果与生信结果的偏差
```

它们各自有 `case_id`、`subject`、`status`、`candidate_refs` 和人工决定；不能因为一个 case 未完成而阻塞无关任务，也不能用一个大 case 代替所有任务。

### 17.6 失败与选择

`failure_policy` 必须显式：

```text
block_dependents     = 前置失败则下游阻塞
continue_independent = 无关任务继续
retry_only           = 只重试可重试任务
```

示例：

```text
T1 失败：
  T2 继续
  T3 因依赖 T1 阻塞
  T1 产生 StepIncident / Repair
  T2 的 checkpoint 和结果不受 T1 影响
```

替代方案：

```text
A、B 均完成
  -> SelectionArbitrationCase
  -> human decision: select A / select B / accept both / reject both / rerun
  -> 未选择结果保留，不删除
```

### 17.7 审计事件

```text
task.dependency_registered
task.ready
task.dispatched
task.started
task.result_recorded
task.failed
task.retried
task.join_evaluated
arbitration.case_created
arbitration.decision_recorded
task.selected
task.not_selected
task.blocked_by_dependency
```

事件必须带：

```text
protocol_hash
work_package_id
task_id
depends_on
assignment_id
run_id / wet_lab_execution_id
candidate_refs
decision_id
```

### 17.8 与现有对象的映射

```text
05 Task / TaskAssignment
  -> 新增 StudyExecutionGraph / TaskDependency
  -> 独立任务映射到 BioRun / MedicalAgent task / WetLabTask
  -> 每个 Task 保留自己的 checkpoint / incident / evidence
  -> 有冲突或选择时再建 ArbitrationCase
  -> 最后 IntegrationTask / Report
```

当前缺口：

```text
StudyExecutionGraph / TaskDependency
并行调度和 fork-join
multiple ArbitrationCase per WorkPackage
TaskResult 的独立 review
join / selection / failure policy
```

---

## 18. 相关设计：执行基础设施与平台自审计

05 依赖的执行位置、网络、HPC、实验室接入和平台自身审计，见：

- [06 研究执行基础设施与平台自审计——详细设计方案](06-research-execution-infrastructure-and-platform-audit-design.md)
