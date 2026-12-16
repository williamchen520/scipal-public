# Worklog: 前端细节页第二轮（证据 / 时间线 / 长文本）

> 日期：2026-12-16
> 分支：`feat/frontend-detail-pages`
> 状态：Pending Review

## 1. 范围

延续第一轮“修显示 bug + 统一视觉基线”，只做 3–5 个高频细节页：

- Platform Audit / Incident
- Run
- Case Cockpit
- Report
- HITL 仲裁

原则：不做装饰性重设计，优先可读性、长文本、时间线、证据结构和表格溢出。

## 2. 改动

```text
web/src/views/BioPlatform.vue
  - 三个表格加 .table-wrap 横向滚动容器

web/src/views/BioIncident.vue
  - Repair 表格横向滚动；dl/dt/dd 长文本换行；card min-width 0

web/src/views/BioCaseCockpit.vue
  - Runs 表格横向滚动；Reviews / Decision Trace 加时间线样式

web/src/views/BioReport.vue
  - Evidence / Artifacts / Runs 改为可折叠 details 块（默认展开）
  - section 长文本 overflow-wrap；JSON 块限高滚动；头部/标题支持换行

web/src/views/BioRun.vue
  - QC Metrics / Artifacts 表格横向滚动

web/src/views/Hitl.vue
  - 仲裁理由从单行 input 改为 textarea，适合长判断依据

web/e2e/web.spec.ts
  - 对应更新 .reason input → .reason textarea 选择器
```

## 3. 验证

```text
npm run build: OK
npm test: 2 files / 6 tests passed
npm run test:e2e: 17 tests passed
```

## 4. 后续

- 如果提供截图，可继续做具体页面的视觉修复。
- 证据抽屉可留到有真实 claim/evidence 数据加载需求时再做，避免过度设计。


## 5. 追加：其余高频页面的兜底与排版

- `PaperList.vue`: `papers` 为空回退 `[]`，`total` 回退 `0`；卡片 hover/阴影。
- `Search.vue`: `papers` 为空回退 `[]`，`total` 回退 `0`；摘要/长文本自动换行。
- `PaperDetail.vue`: 标题与审计记录长文本换行；审计记录使用纵向列表。
- `Qa.vue`: 回答与引用长文本换行；引用项增加间距与链接强调。
- `Review.vue`: 综述正文自动换行，避免长 token 溢出。
- `BioSites.vue`: DataAssets 表格加横向滚动容器；card min-width 兜底。

追加验证：

```text
npm run build: OK
npm test: 2 files / 6 tests passed
npm run test:e2e: 17 tests passed
```
