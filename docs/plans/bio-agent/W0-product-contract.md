# W0 Bio Case Workbench 产品契约与信息架构

> 日期：2026-12-15  
> 状态：done（W0 文档）  
> 关联：`01-product-workbench-plan.md`  
> 范围：状态机、页面 IA、gate、路由/API 映射、Wireframe、API 读模型缺口  
> 不写 Vue 页面、不新增业务 API

---

## 1. 定位

```text
Bio Case Workbench = Case 驱动的研究工作台
主状态是 Case / TaskGraph / Run / Evidence / Report
聊天是入口之一，不是状态源
DSH 是代码/Agent 客户端，不是主 UI 和运行时
```

## 2. 产品对象

```text
BioCase
  case_id / title / objective / assay / organism / data_class / context

TaskGraph
  task_graph_id / version / plan_hash / nodes / edges / status

Run
  run_id / run_version / case_id / task_graph_id / plan_hash / tool release /
  site / data assets / errors / artifacts / metrics

QC / Evidence
  QC metric / threshold / artifact / computed EvidenceRef / claim

Report
  report_id / case_id / revision / sections / evidence refs / signoff

Code
  CodeSnapshot / CodeWorkspace / CodeDerivation / ToolRelease
```

## 3. 用户和角色

第一版产品角色：

```text
analyst
  创建 Case、编辑计划、发起 run、查看 QC

reviewer
  批准计划、审核 QC/结果、签字报告

code_owner
  在 CodeWorkspace 中修改代码、提交 derivation

admin
  管理 site/data、查看审计、发布权限（后续）
```

第一版可把 analyst 和 reviewer 设为同一个 human user，但界面仍显示“人类确认”动作和审计记录。

## 4. Case 状态机（UI 派生状态）

数据库不新增第二套 case 状态；界面从 task graph / run / report 派生。

```text
draft
  -> planning
  -> awaiting_plan_approval
  -> ready_to_run
  -> running
  -> awaiting_qc_review
  -> report_draft
  -> awaiting_report_signoff
  -> signed
  -> archived
```

异常分支：

```text
blocked
  没有 site、数据不可用、任务图未批准、等待人工决定

failed
  run 失败或 QC hard gate 失败

needs_replan
  QC 或 review 要求修改计划
```

## 5. Gate 模型

```text
plan_gate
  TaskGraph 必须 approved 后才能创建 run

data_site_gate
  raw/mixed 数据必须在数据所在地执行
  无兼容 site 时显示 stable denial code

qc_gate
  hard fail 不能进入报告
  warning 必须人工复核

report_gate
  draft -> reviewed -> signed
  signed 才能正式导出

release_gate
  ToolRelease draft -> human approved -> active
  Agent 不能自批
```

Research Mode 默认：

```text
一次计划批准 + QC 人工复核 + 报告人工签字
```

Regulated Mode 后续再增加 per-node high-risk gates。

## 6. 信息架构

```text
/bio/cases                          Case List
/bio/cases/:case_id                 Case Cockpit
/bio/cases/:case_id/plan            TaskGraph / Plan
/bio/runs/:run_id                   Run / QC / Evidence
/bio/cases/:case_id/report          Report / Review / Signoff
/bio/code                           Code Workbench
/bio/sites                          Site / Data / B4 pre-research
```

导航：

```text
Cases
  -> Case Cockpit
     -> Plan
     -> Runs
     -> QC / Evidence
     -> Report
Code
Sites & Data
Audit
```

## 7. 页面契约

### Case List

```text
显示：标题 / assay / organism / data_class / 状态 / 当前 gate / 最近活动
筛选：assay / status / gate
动作：新建 Case、打开、刷新
空态：还没有 Case，创建一个合成 RNA-seq QC 示例
```

### Case Cockpit

```text
顶部：标题 / 当前状态 / 当前需要人做什么
左栏：Case context、数据资产、TaskGraph 摘要、runs
中间：当前 gate 卡片、run 摘要、QC/evidence、report
右栏：Agent 对话/解释、审计/decision trace
```

必须显示：

```text
下一步动作
阻塞原因
数据 site
approved plan hash
最新 run 状态
当前报告状态
```

### Plan / TaskGraph

```text
画布：nodes + typed edges
节点：tool release / parameters / inputs / outputs / site / gate
侧栏：参数、审批人、风险、plan hash
动作：修改计划、冻结版本、提交审批、批准
```

批准按钮必须走 human action；Agent 不得调用批准。

### Run / QC / Evidence

```text
Run：run_version、tool release、site、dataset、image digest、status、lease
Obs：counts/progress/task attempts
QC：metric、value、threshold、pass/review/fail
Artifacts：role、sha256、media type
Evidence：computed metric -> 现有 claim
```

没有 artifact 或 metric 时显示“不可用”，不伪造。

### Report / Review / Signoff

```text
报告章节：问题 / 数据 / 方法 / QC / 发现 / 限制 / 下一步
引用：run_id / artifact_id / evidence_refs
Review：verdict / risks / next_action
Signoff：human / timestamp / revision
```

### Code Workbench

```text
CodeSnapshot 搜索
CodeWorkspace 打开
diff / tests / SBOM / license
CodeDerivation candidate
ToolRelease draft / approve
```

严格显示：

```text
derivation 不是生产工具
draft 不是 runnable release
```

### Site / Data

```text
site 列表：kind / status / runner_kind / data classes / mounts
data asset：site / data_class / sha256 / governance
locality 失败原因
B4 仪器入口显示 pre-research，不显示伪上传按钮
```

## 7.1 Wireframes（ASCII）

### Case List

```text
+--------------------------------------------------------------+
| Bio Cases                         [New Case] [Filter]        |
+--------------------------------------------------------------+
| RNA-seq QC / synthetic     awaiting plan approval   [Open]   |
| scRNA QC / public          running                  [Open]   |
| Flow data                  pre-research (B4)        [Info]   |
+--------------------------------------------------------------+
```

### Case Cockpit

```text
+------------------------------------------------------------------+
| Case: RNA-seq QC    [awaiting plan approval]   [Open Plan]      |
+-----------------------+--------------------------+---------------+
| Data                  | Next action              | Agent         |
|  dataset_1            | Approve TaskGraph        | Explain...    |
|  site_local / raw     |  [Review plan]           |               |
|                       |                          |               |
| Plan                  | Run                      | Audit         |
|  tg_... v1            |  (no run yet)            |  trace...     |
|  plan_hash sha256...  |                          |               |
|                       | QC / Evidence            |               |
| Report                |  (pending)               |               |
|  (no report)          |                          |               |
+-----------------------+--------------------------+---------------+
```

### Plan Approval

```text
+------------------------------------------------------------------+
| TaskGraph v1  plan_hash sha256:...        [Approve Plan]         |
+----------------------+-------------------------------------------+
| Graph                | Inspector                                 |
|  [input]             |  node: qc                                 |
|    -> [QC tool]      |  tool release: scanpy.qc@1.0.0            |
|    -> [QC gate]      |  parameters: {...}                        |
|    -> [human gate]   |  site: local                              |
|                      |  gate: plan approval                      |
+----------------------+-------------------------------------------+
```

## 8. API 映射

### 现有可用

```text
GET/POST /api/bio/cases
GET      /api/bio/cases/<id>
POST     /api/bio/cases/<id>/task-graphs
GET      /api/bio/task-graphs/<id>
POST     /api/bio/task-graphs/<id>/approve
POST     /api/bio/runs
GET      /api/bio/runs/<run_id>
POST     /api/bio/runs/<run_id>/computed-evidence
POST     /api/bio/reports
POST     /api/bio/reviews
POST     /api/bio/observations
POST     /api/bio/decision-traces
GET/POST /api/bio/sites
GET/POST /api/bio/data-assets
POST     /api/bio/schedule
GET/POST /api/bio/code-workspaces
POST     /api/bio/code-workspaces/<id>/derivations
GET      /api/bio/code-derivations/<id>
POST     /api/bio/tool-releases
POST     /api/bio/tool-releases/<tool_id>/<version>/approve
GET      /api/bio/tool-releases/<tool_id>/<version>
```

### W1 前置读接口缺口（W0 发现）

Cockpit 需要按 Case 读取，但当前 B8 只提供写入/详情：

```text
GET /api/bio/cases/<case_id>/runs
GET /api/bio/cases/<case_id>/task-graphs
GET /api/bio/cases/<case_id>/reports
GET /api/bio/cases/<case_id>/reviews
GET /api/bio/cases/<case_id>/decision-traces
GET /api/bio/runs/<run_id>/observations
GET /api/bio/tool-releases
```

还需要确认或补：

```text
Report review / signoff 的更新接口
Run QC decision / QC review 接口
Artifact 列表接口（按 run / case）
```

结论：

```text
W1 不能只写前端；
先补 Case 读模型 API，或在 W1.0 明确用哪些现有接口/空值；
否则 Cockpit 只能显示写入后的孤立 run。
```

## 9. 错误/空态

```text
无 Case：创建示例
无 site：显示可注册 site / 选择公共数据
raw 数据跨 site：显示 data_locality_denied
无 approved graph：禁用 Run，显示“等待计划批准”
无 run：显示“计划已批准，可执行”
无 metric：显示“尚未产生 QC”
无 claim：computed evidence 按钮禁用，提示先建立 claim
无仪器数据：显示 B4 pre-research
```

错误统一显示：

```text
code
human-readable message
next action
```

不显示原始 stack trace。

## 10. DSH 边界

```text
DSH 可以创建/修改 CodeWorkspace
DSH 可以提交 CodeDerivation
DSH 可以读 Case/Plan/Run/Evidence
DSH 不可以：
  直接写 DB
  直连 SiteRunner
  自行批准 TaskGraph / ToolRelease
  自动接受 claim
  成为 Case 状态权威
```

## 11. W0 验收

```text
[ ] 状态机、gate、角色、路由明确
[ ] 三屏 Wireframe 完成
[ ] API 映射明确
[ ] 读模型缺口列为 W1 前置
[ ] DSH 边界明确
[ ] 未写业务代码
```

## 12. 下一步

```text
W1.0：补 Case 读模型 API / 确认接口
W1：Case List + Case Cockpit
W2：TaskGraph/Plan 审批
W3：Run/QC/Evidence
```
