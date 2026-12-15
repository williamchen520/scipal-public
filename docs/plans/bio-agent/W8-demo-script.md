# W8 Bio Case Workbench 演示脚本

> 目标：在没有 HPC / 仪器数据的条件下，演示 Case → Plan → Run/QC → Report → Code 的产品链路。
> 前提：本地 app 可运行、已登录、当前 workspace 有可用的 synthetic/public 数据和 run（若没有真实 run，Run 页面会显示空态，不伪造结果）。

## 1. Case

```text
/bio/cases
  → 新建 Case
  → assay: bulk RNA-seq
  → organism: human
  → data class: public
  → 创建并打开
```

期望：

```text
Cockpit 显示 case 状态、当前 gate、next action
Mode 默认 Research
```

## 2. Plan

```text
Cockpit → 打开 Plan
  → 新建计划版本
  → 提交 graph JSON
  → Approve Plan（human action）
```

期望：

```text
未批准 graph 不能进入 run
批准后显示 approver 和 plan_hash
```

## 3. Run / QC

```text
Cockpit → Run
  → 查看 observations / metrics / artifacts
  → QC Review：通过 / 需复核 / 拒绝
  → Computed Evidence：输入已有 claim_id，选择 metric
```

期望：

```text
QC review 写入 review record
computed evidence 只挂到已有 claim
不自动创建/接受 claim
```

没有 run 时：

```text
页面显示空态与“计划批准后才能启动”，不伪造指标
```

## 4. Report

```text
Cockpit → Report
  → 创建报告草稿
  → Review：通过 / 需修改 / 反驳
  → reviewed 后 Human Signoff
```

期望：

```text
draft -> reviewed -> signed
signoff 需要 human action
signed 报告不可修改
```

## 5. Code

```text
/bio/code
  → 新建 CodeWorkspace
  → 提交 Derivation（patch/tests/SBOM）
  → 创建 ToolRelease draft
  → human approve
```

期望：

```text
derivation 只进入 candidate
draft release 不能运行
approve 后才进入可用 release
```

## 6. Sites / Data

```text
/bio/sites
  → 查看 site/data 状态
  → 登记 meta-data
```

期望：

```text
B4 pre-research banner 明确显示
不提供仪器数据上传入口
raw 数据只登记元数据，不跨 site 调度
```

## 7. 边界

```text
没有真实 HPC/TES 联调
没有真实仪器电脑/FCS 数据
没有真实 Nextflow run 执行器时，Run/QC 依赖已有 run 数据
DSH 负责真实代码编辑，浏览器只记录 derivation/release 门禁
```
