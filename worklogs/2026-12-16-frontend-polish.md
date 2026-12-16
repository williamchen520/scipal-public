# Worklog: 前端显示 bug 与视觉一致性第一轮

> 日期：2026-12-16
> 分支：`fix/frontend-bugfix-polish`
> 状态：Pending Review

## 1. 目标

按“先修显示 bug、再统一视觉基线；不追求华丽”的原则，处理高频页面的可见问题：

- 修复可能的空数组/空字段渲染问题
- 统一顶部导航、按钮、徽章、表格、错误/空态的视觉规范
- 保持 Vue 3 + TypeScript + Vite 技术栈，不引入新框架

## 2. 改动

```text
web/src/assets/main.css
  - 设计 token：背景、面板、边框、文字、强调色、状态色、圆角、阴影
  - topbar sticky + 分组导航；按钮 hover/focus、badge、表格基础样式、响应式断点

web/src/App.vue
  - 导航链接包进 nav-links，支持换行和 active 高亮

web/src/views/Audit.vue
  - page.events 兜底 []；stats.by_action/by_actor 兜底 []；表格加横向滚动容器
  - 保留 e2e 依赖的 .stats/.audit-table/.detail-row/.filters

web/src/views/BioPlatform.vue
  - readiness.blockers/checks/counts/external_requirements、report.counts/recent.runs 空值兜底

web/src/views/BioCaseCockpit.vue / BioPlan.vue / BioCodeWorkbench.vue
  - short() 支持 null/undefined/空串，显示 — 而不是抛错

web/src/views/BioCaseList.vue / Hitl.vue
  - API 列表字段缺失时回退 []
```

## 3. 证据

```text
cd D:\sciPal\web
npm run build: OK（vue-tsc + vite build）
npm test: 2 test files, 6 tests passed
npm run test:e2e: 17 tests passed
```

## 4. 风险与后续

- 本轮是 P0 显示修复 + P1 视觉基线第一轮，不做大规模页面重构。
- 还没有真实用户截图/复现记录；后续可根据具体截图继续补 bug。
- 建议下一轮只挑 3–5 个高频页面做更细的证据抽屉/时间线/长文本排版，不追求动画和装饰。
