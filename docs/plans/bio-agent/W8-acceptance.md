# W8 产品层验收记录

> 日期：2026-12-15  
> 范围：Bio Case Workbench 产品层（W0–W8）  
> 结果：通过（静态契约 + API 回归 + Web 单测 + Web build）

## 静态契约

```text
8 个页面/API 文件存在
9 个关键 API 路由存在
B4 gate = pre_research
```

## 回归

```text
API tests: 43 tests OK
Web tests: 6 tests OK
Web build: OK
```

## 覆盖

```text
Case List / Cockpit
Plan/TaskGraph approval
Run / QC / computed evidence
Report review/signoff
CodeWorkspace / Derivation / ToolRelease
Site/Data + B4 pre-research
Research/Regulated mode
human action gates
```

## 未覆盖

```text
真实 HPC/TES 执行
真实仪器电脑/FCS 数据
真实 Nextflow 全链路
浏览器 Playwright E2E（当前用 Web 单测 + API 回归）
```

## 结论

产品层 W0–W8 已完成；B4 仪器数据仍为 pre-research。没有真实运行器时，Run/QC 页面只能消费已有 run，不伪造执行结果。
