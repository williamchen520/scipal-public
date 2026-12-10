# pdf.js viewer

## 当前状态

- `frontend/vendor/pdf.min.js` 仍是 3.11.174，**未做 4.x ESM 迁移**。
- `frontend/viewer.html` 已设置：
  - `isEvalSupported: false`
  - `enableScripting: false`

这两项缓解 CVE-2024-4367 的字体 eval 路径，但不改变 pdf.js 版本。

## 为什么不在旧 viewer 上迁 4.x

旧 viewer 是内联脚本 + 全局 `pdfjsLib` + `onclick`。
pdf.js 4.x 只提供 ESM，迁移需要重写加载、worker 和事件绑定；
前端即将改 Vue3，这份改动会作废。

## Vue3 接入要求

```text
pdfjs-dist >= 4.2.67
import * as pdfjsLib from 'pdfjs-dist'
GlobalWorkerOptions.workerSrc = ...
getDocument({ url, isEvalSupported: false, enableScripting: false })
组件卸载时 loadingTask.destroy()
```

旧 viewer 在 Vue3 上线前保持冻结；若此间需要更强隔离，
把 viewer 放到独立无 cookie 子域，而不是继续改旧 HTML。
