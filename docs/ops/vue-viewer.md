# Vue viewer：E2E 与 Vite 迁移评估

## 当前实现

`frontend/viewer-vue.html` 是免构建的 Vue 3 ESM 页面：

```text
/vendor/vue.esm-browser.prod.js
/vendor/pdf.min.mjs
/vendor/pdf.worker.min.mjs
```

优点：无需 Node 构建，Flask 直接静态托管；
缺点：没有 SFC、没有 tree-shaking、Vue 运行时编译器也在包内。

## 浏览器 E2E

```bash
cd frontend/e2e
npm ci
npx playwright test
```

覆盖：

```text
Vue 挂载
pdf.js 渲染 canvas
X-SciPal-License -> 顶部许可条
页码 1 / 1
无 pageerror
```

## Vite 迁移评估

### 现在不迁

- 主前端仍是 `frontend/*.html`，没有 Vite 壳。
- 单独把 viewer 迁 Vite 会引入第二套构建产物和部署步骤。
- 当前 E2E 已证明免构建方案可用。

### 将来迁移条件

```text
1. 主前端开始 Vue3 + Vite
2. viewer 改成 PdfViewer.vue
3. pdfjs-dist / vue 从 vendor 移到 package.json
4. 构建产物输出到 frontend/dist，由 Flask 静态托管
5. E2E 改为对 dist 跑
```

迁移时保留：

```text
isEvalSupported: false
enableScripting: false
loadingTask.destroy on unmount
X-SciPal-License 展示
```
