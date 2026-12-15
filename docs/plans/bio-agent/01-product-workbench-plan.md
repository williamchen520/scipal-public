# Bio Case Workbench 产品计划表（v0.11）

> 日期：2026-12-15  
> 状态：completed；W0–W8 done；B4 pre-research remains open  
> 机器可读：`01-product-workbench-plan.json`  
> W8 产物：`W8-demo-script.md` / `W8-acceptance.md`  
> W0 产物：`W0-product-contract.md` / `W0-product-contract.json`  
> 依赖：B1–B9 已完成的执行、证据与验收基座；B4 仍为 pre-research  
> 目标：先做 Case 驱动的 Research Mode 工作台，不做聊天式空壳，不做真实 HPC/仪器联调

---

## 1. 产品决策

| 编号 | 决策 | 结论 |
|---|---|---|
| D1 | 主对象 | BioCase，不是聊天或单个 run |
| D2 | 第一用户 | 生信工程师/科研用户 |
| D3 | 第一模式 | Research Mode；Regulated/Clinical 后置 |
| D4 | 第一 assay | bulk RNA-seq QC |
| D5 | 第一数据 | synthetic 或公开数据 |
| D6 | 第一执行位置 | 本机 site；HPC/仪器不作为第一版前提 |
| D7 | 计划审批 | 一次计划批准 + QC/报告人工签字 |
| D8 | UI 主入口 | SciPal Web；DSH 作为代码/Agent 客户端，不是唯一入口 |
| D9 | 代码能力 | DSH CodeWorkspace；生产只接受人工批准的 ToolRelease |
| D10 | 仪器设备 | B4 仍为 pre-research；UI 只显示研究入口和缺口 |

## 2. 第一版三屏

```text
1. Case List
2. Case Cockpit
3. TaskGraph / Plan 审批
```

随后扩展：

```text
Run + QC + Evidence
Report / Review / Signoff
Code Workbench / Derivation
```

## 3. 路由与组件

| 路由 | 页面 | 主要 API | 状态 |
|---|---|---|---|
| `/bio/cases` | Case 列表 | `GET /api/bio/cases` | planned |
| `/bio/cases/:case_id` | Case Cockpit | `GET /api/bio/cases/<id>` | planned |
| `/bio/cases/:case_id/plan` | TaskGraph/Plan | `POST/GET task-graphs`, `approve` | planned |
| `/bio/runs/:run_id` | Run/QC/Evidence | runs / evaluations / observations | planned |
| `/bio/cases/:case_id/report` | Report/Review | reports / reviews | planned |
| `/bio/code` | Code Workbench | code-workspaces / derivations / tool-releases | planned |

建议前端位置：

```text
web/src/views/bio/BioCaseList.vue
web/src/views/bio/BioCaseCockpit.vue
web/src/views/bio/BioTaskGraph.vue
web/src/views/bio/BioRun.vue
web/src/views/bio/BioReport.vue
web/src/views/bio/BioCodeWorkbench.vue
web/src/api/bio.ts
```

## 4. 计划表

| 阶段 | 目标 | 关键任务 | 产出 | 验收 |
|---|---|---|---|---|
| W0 | 产品契约与信息架构 | 定义状态、gate、角色、路由、API 映射、空态/错误态；确认 DSH 边界 | [W0-product-contract.md](W0-product-contract.md) | done；W1 需先补读模型 API |
| W1 | Case List + Case Cockpit | 列表、创建、状态、当前 gate、数据资产、runs、审计摘要 | 2 个页面 + API client | 能打开一个合成 RNA-seq case；未授权操作不可用 |
| W2 | TaskGraph / Plan 审批 | 节点/边展示、plan hash、版本、human approve、拒绝/修改路径 | Plan 页面 + gate 组件 | 未批准 graph 不能进入 run；批准后 hash 可追溯 |
| W3 | Run / QC / Evidence | run 卡片、observation、metrics、QC gate、artifact 链接、computed evidence 按钮 | Run 页面 + QC/Evidence 卡片 | 合成 run 完成后显示指标；证据仅挂已有 claim |
| W4 | Report / Review / Signoff | 报告草稿、evidence refs、review、人工签字 | Report 页面 + signoff gate | 未签字报告不能标为 signed；review/decision trace 可见 |
| W5 | Code Workbench / Derivation | CodeSnapshot 搜索、workspace、diff、tests、derivation、ToolRelease 草案/审批 | Code 页面 + release gate | draft release 不能运行；approve 后才能引用 |
| W6 | Risk / Mode | Research/Regulated 展示、审批策略、审计 | 权限/模式配置 | 高风险 gate 不可被 Agent 自批 |
| W7 | Site/Data 入口与 B4 预研 | site/data 状态、locality 拒绝原因、B4 pre-research 提示 | 设置/数据页 | 无仪器数据时明确显示 pre-research，不伪造能力 |
| W8 | Demo 与验收 | 合成 RNA-seq QC 全链路、代码二次开发演示、Playwright/API 回归 | demo 脚本 + 验收报告 | Case→Plan→Run→QC→Report 链路通过 |

## 5. MVP 垂直切片

```text
合成 bulk RNA-seq
  -> 新建 Case
  -> Agent 生成 TaskGraph
  -> human approve plan
  -> 本机 Run
  -> QC metrics
  -> computed evidence（已有 claim）
  -> Report draft
  -> human signoff
```

代码能力演示放在 MVP 之后：

```text
用户要求修改 QC 规则
  -> DSH CodeWorkspace
  -> patch / tests / SBOM
  -> CodeDerivation candidate
  -> ToolRelease draft
  -> human approve
  -> 新 release run
```

## 6. Gate 设计

```text
plan gate
  TaskGraph 必须 human approve

data/site gate
  raw/mixed 数据只在本机/设备 site；无匹配时显示稳定拒绝原因

result gate
  QC 通过/复核/拒绝由人确认

report gate
  draft -> reviewed -> signed；signed 后才能正式导出

release gate
  ToolRelease draft -> approved；Agent 不可自批
```

研究模式第一版可以先：

```text
一次计划批准 + QC 人工复核 + 报告人工签字
```

高保障模式后续再增加每节点 gate。

## 7. 不进入第一版

```text
真实 HPC/TES 联调
真实仪器电脑/FCS 接入
临床自动结论
Agent 自动接受 claim
Agent 自动发布 ToolRelease
聊天作为唯一状态源
DSH 运行时插件化承载生产 run
跨租户共享数据
```

## 8. 验收问题

```text
1. 打开系统是否先看到 Case，而不是空白聊天？
2. 未批准的计划是否能阻止 run？
3. QC 指标能否回到 run/artifact/tool/image？
4. 报告签字前是否不能成为正式输出？
5. DSH 修改代码是否只能进入 derivation/draft release？
6. 没有仪器电脑时是否明确显示 B4 pre-research，而不是假入口？
7. 从 Case 到 Report 是否能完整追溯？
```

## 9. 建议下一步

```text
W0：先写信息架构/状态机/API 映射/Wireframe
W1：Case List + Case Cockpit
W2：TaskGraph/Plan 审批
W3：Run/QC/Evidence
```

在 W0 评审通过前，不开始写新的 Vue 页面。

---

## 10. W1.0 读模型完成（2026-12-15）

已补只读 API：

```text
GET /api/bio/cases/<case_id>/runs
GET /api/bio/cases/<case_id>/task-graphs
GET /api/bio/cases/<case_id>/reports
GET /api/bio/cases/<case_id>/reviews
GET /api/bio/cases/<case_id>/decision-traces
GET /api/bio/runs/<run_id>/observations
GET /api/bio/tool-releases
```

仍未补（W1 后续/相关页面）：

```text
report review / signoff 更新接口
run QC decision 接口
artifact 按 run/case 列表
```

W1 页面仍待开始。

---

## 11. W1 完成（2026-12-15）

```text
web/src/api/bio.ts
web/src/views/BioCaseList.vue
web/src/views/BioCaseCockpit.vue
web/src/router/index.ts
web/src/App.vue
```

能力：

```text
Case List：读取、创建、空态、打开 Case
Case Cockpit：按 Case 读取 TaskGraph / runs / reports / reviews / decision traces
派生 UI 状态与 next action
显示 plan_hash、run、report、review、audit
```

验证：

```text
npm run build: OK
npm test: 2 tests OK
```

W1 状态：done；W2 Plan 页面未开始。

---

## 12. W2 完成（2026-12-15）

```text
web/src/views/BioPlan.vue
web/src/api/bio.ts
web/src/router/index.ts
web/src/views/BioCaseCockpit.vue
```

能力：

```text
/bio/cases/:case_id/plan
计划版本列表
TaskGraph nodes/edges
plan_hash 显示
新建计划版本（原型 JSON 编辑器）
human approve
批准后显示 approver / timestamp
Cockpit 增加 Plan 入口
```

验证：

```text
npm run build: OK
npm test: 2 tests OK
```

W2 状态：done；W3 Run/QC/Evidence 未开始。

---

## 13. W3 完成（2026-12-15）

```text
web/src/views/BioRun.vue
web/src/api/bio.ts
web/src/router/index.ts
services/runtime/bio_cases.py
routes/bio.py
tests/test_bio_run_detail_routes.py
```

能力：

```text
/bio/runs/:run_id
execution observations
run metrics
artifacts
QC review：通过 / 需复核 / 拒绝
computed evidence 挂到已有 claim
```

新增 API：

```text
GET  /api/bio/runs/<run_id>/artifacts
GET  /api/bio/runs/<run_id>/reviews
POST /api/bio/runs/<run_id>/reviews
```

验证：

```text
npm run build: OK
npm test: 2 tests OK
W3 route tests: 4 tests OK
validate_arch: json_routes=418 app_routes=418
```

W3 状态：done；W4 Report/Review/Signoff 未开始。

---

## 14. W4 完成（2026-12-15）

```text
web/src/views/BioReport.vue
web/src/api/bio.ts
web/src/router/index.ts
web/src/views/BioCaseCockpit.vue
services/runtime/bio_cases.py
routes/bio.py
tests/test_bio_report_routes.py
```

能力：

```text
/bio/cases/:case_id/report
报告版本列表
创建报告草稿
报告 sections / evidence / artifacts / runs
report review：supported / needs_work / refuted
reviewed 后才能 human signoff
signed 报告不可修改
```

新增 API：

```text
GET  /api/bio/reports/<report_id>
GET  /api/bio/reports/<report_id>/reviews
POST /api/bio/reports/<report_id>/review
POST /api/bio/reports/<report_id>/signoff
```

验证：

```text
npm run build: OK
npm test: 2 tests OK
W4 route tests: 5 tests OK
validate_arch: json_routes=422 app_routes=422
```

W4 状态：done；W5 Code Workbench 未开始。

---

## 15. W5 完成（2026-12-15）

```text
web/src/views/BioCodeWorkbench.vue
web/src/api/bio.ts
web/src/router/index.ts
web/src/App.vue
services/runtime/code_workspaces.py
routes/bio.py
```

能力：

```text
/bio/code
CodeWorkspace 列表 / 创建
CodeDerivation 记录与列表
patch / tests / SBOM / license
ToolRelease draft
human approve
draft release 明确不可运行
```

新增 API：

```text
GET /api/bio/code-workspaces/<code_workspace_id>/derivations
```

验证：

```text
npm run build: OK
npm test: 2 tests OK
code workspace/tool release route tests: 17 tests OK
validate_arch: json_routes=423 app_routes=423
```

W5 状态：done；W6 Risk/Mode 未开始。

边界：

```text
DSH 负责真实代码编辑与测试
浏览器记录 workspace/derivation/release
生产只接受 human approved ToolRelease
```

---

## 16. W6 完成（2026-12-15）

```text
deploy/sql/119_bio_case_mode.sql
services/runtime/bio_modes.py
services/runtime/bio_cases.py
routes/bio.py
web/src/views/BioCaseCockpit.vue
web/src/views/BioCaseList.vue
tests/test_bio_modes.py
```

能力：

```text
bio_cases.mode：research / regulated
GET  /api/bio/cases/<id>/mode
POST /api/bio/cases/<id>/mode（human action）
Cockpit 显示 mode / gates / agent approval blocked
mode 切换写 decision trace
```

策略：

```text
research gates: plan / qc / report / release
regulated gates: plan / data_site / qc / report / release / case_lock
agent_may_approve: false
```

验证：

```text
W6 tests: 6 tests OK
validate_arch: json_routes=425 app_routes=425
migration lock: 119_bio_case_mode
```

W6 状态：done；W7 Site/Data + B4 pre-research 入口未开始。

---

## 17. W7 完成（2026-12-15）

```text
web/src/views/BioSites.vue
web/src/api/bio.ts
web/src/router/index.ts
web/src/App.vue
```

能力：

```text
/bio/sites
Site 列表 / 登记
DataAsset 元数据列表 / 登记
B4 pre-research 明确提示
Locality 规则说明：跨 site raw 返回 data_locality_denied
不提供仪器数据上传入口
```

验证：

```text
npm run build: OK
npm test: 2 tests OK
```

W7 状态：done；W8 Demo 与验收未开始。

边界：

```text
仪器电脑 / 真实 FCS 数据仍为 pre-research
DataAsset 表单只登记元数据，不上传 raw 数据
```

---

## 18. W8 完成（2026-12-15）

```text
scripts/bio_workbench_acceptance.py
tests/test_bio_workbench_acceptance.py
web/src/api/bio.test.ts
docs/plans/bio-agent/W8-demo-script.md
docs/plans/bio-agent/W8-acceptance.md
```

验收结果：

```text
API tests: 43 tests OK
Web tests: 6 tests OK
Web build: OK
static files/routes: OK
B4 gate: pre_research
```

W8 状态：done；产品计划 W0–W8 完成。

未覆盖：

```text
真实 HPC/TES
真实仪器电脑/FCS
真实 Nextflow 全链路
浏览器 Playwright E2E
```
