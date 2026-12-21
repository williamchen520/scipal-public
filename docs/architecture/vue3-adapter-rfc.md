# Vue 3 前端适配 RFC

- 状态：Accepted（2026-12-11）
- 决策人：维护者
- 适用范围：`web/`、`frontend/`、Flask 静态托管、Caddy、API 契约

---

## 1. 决策摘要

| 决策 | 结论 |
|---|---|
| SPA 与 API 的域名 | **子域隔离**：`app.<domain>` / `api.<domain>` |
| API 契约 | OpenAPI 3.1 为唯一真相，生成 TypeScript 类型 |
| 任务模型 | 先统一轮询封装，后续加 SSE |
| 删除 | 软删除 + 后台清理，API 返回 202 + task_id |
| 许可/撤稿 | 作为一等 UI 状态，前端必须可见 |

---

## 2. 目标拓扑

```text
https://app.example.com      Vue 3 SPA（Caddy -> web/dist）
https://api.example.com      Flask API
https://api.example.com/api/papers/<id>/pdf   签名 PDF
```

### 2.1 为什么子域隔离

```text
1. SPA 的 XSS 不直接拥有 API 源
2. CSP / frame-ancestors 可以分别收紧
3. PDF 阅读器可放在 app 源，API cookie 不随静态资源发送
4. 未来可把 API 放到内网/独立网关
```

### 2.2 Cookie 与 CORS

```text
Set-Cookie: scipal_session=...; HttpOnly; Secure; SameSite=Lax; Path=/
不设置 Domain（host-only，仅 api.<domain>）
```

`app.<domain>` 与 `api.<domain>` 属于同一 site（同一注册域），
因此 `SameSite=Lax` 的 cookie 仍会随 `fetch(..., {credentials: 'include'})` 发送。

CORS：

```text
Access-Control-Allow-Origin: https://app.example.com   （精确匹配，不使用 *）
Access-Control-Allow-Credentials: true
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE, OPTIONS
Vary: Origin
```

禁止：

```text
Access-Control-Allow-Origin: *
credentials + wildcard
把 session cookie 设到父域
```

### 2.3 CSRF

```text
GET /api/auth/csrf -> {csrf_token}
写请求带 X-CSRF-Token
服务端 double-submit 校验
```

只对 cookie 会话生效；Bearer 的 MCP/agent 调用不受 CSRF 影响。

### 2.4 PDF

签名 URL 指向 API 子域：

```text
https://api.example.com/api/papers/<id>/pdf?token=...&expires=...
```

PDF 响应需要：

```text
Access-Control-Allow-Origin: https://app.example.com
Cross-Origin-Resource-Policy: cross-origin
Content-Type: application/pdf
X-SciPal-License: ...
```

如果浏览器/企业策略不允许跨源 PDF，走 app 源的 BFF 代理，代理只转发签名 URL，
不携带 session cookie。

---

## 3. 目录与边界

```text
web/
  index.html
  src/
    api/
      client.ts        # fetch、401、错误、CSRF、request_id
      generated.ts     # OpenAPI 生成，不手改
    stores/
      session.ts
      tasks.ts
    features/
      papers/
      search/
      qa/
      review/
      arbitration/
    components/
    router/
    i18n/
  tests/               # Vitest
  e2e/                 # Playwright
```

规则：

```text
1. 只有 src/api/client.ts 可以 fetch('/api/...')
2. feature 不直接拼 URL、不直接读 localStorage token
3. generated.ts 由 OpenAPI 生成，CI 校验未漂移
4. 旧 frontend/*.html 冻结；新功能只进 web/
5. 不在 web/ 里写 Flask 模板或内联数据库逻辑
```

### 3.1 当前受治理的前端表面

`ARCHITECTURE.json` 的 `architecture.frontend` 登记当前表面：

```text
web_vue         primary   Vue 3 + TypeScript + Vite，API 只经 web/src/api/client.ts
legacy_pages    legacy    frontend/*.html 与 frontend/src/*.js
                          package-workbench 面板已进入 Vue /bio/code；
                          旧页面保留为受治理例外
desktop_shell   poc       scripts/scipal_desktop.py，PyWebView 窗口
```

桌面壳只连接本地 SciPal API，不直接访问 PostgreSQL，不持有模型密钥；
每次运行生成 `SCIPAL_DESKTOP_TOKEN`，首个页面请求用它建立普通 Flask
session。`scripts/check_frontend_boundary.py` 校验这些声明、路径和边界。

---

## 4. 后端需要补的契约

### 4.1 统一响应

```json
{
  "data": {},
  "error": null,
  "request_id": "req_...",
  "code": null
}
```

错误：

```json
{
  "data": null,
  "error": "human readable",
  "code": "paper_not_found",
  "request_id": "req_...",
  "details": {}
}
```

至少保证：

```text
401 = 未认证
403 = 已认证但无权限/许可
404 = 资源不存在
400 = 参数错误
409 = 状态冲突
202 = 已接受异步任务
```

### 4.2 分页

```text
?limit=50&cursor=<opaque>
{items, next_cursor, total?}
```

禁止每个页面自定义 `offset/page` 语义。

### 4.3 任务

```text
POST /api/... -> 202 {task_id}
GET  /api/tasks/<id> -> {status, progress, result, error}
POST /api/tasks/<id>/cancel
GET  /api/tasks/<id>/events（后续 SSE）
```

### 4.4 许可/撤稿/归属

所有论文/证据/PDF 响应必须带：

```text
license
license_url
uploaded_by（仅授权用户可见）
retracted
retraction_source
```

前端必须能渲染：

```text
CC BY / CC BY-NC / CC BY-ND / unknown
已撤稿红色标识
非上传者受限 PDF 的 403 提示
```

---

## 5. 迁移顺序

```text
阶段 1：web/ 壳、登录、session/CSRF、论文列表/详情、PdfViewer.vue
阶段 2：检索 + QA + 任务轮询
阶段 3：综述 + HITL/仲裁（需要实时）
阶段 4：上传 + 删除 + 许可/撤稿徽标
```

旧页面按页面逐个切换，不一次性删除。

---

## 6. 开发与部署

### 开发

```text
web: Vite dev server
/api 代理到 Flask
cookie 同源（dev 用 localhost 代理）
```

### 生产

```text
Caddy:
  app.<domain> -> web/dist，SPA fallback
  api.<domain> -> Flask
  /assets/* -> immutable cache
  index.html -> no-cache
```

CSP：

```text
app: default-src 'self'; connect-src 'self' https://api.<domain>;
     frame-ancestors 'none'; object-src 'none'
api: default-src 'none'; frame-ancestors 'none'
```

---

## 7. 治理

前端纳入与后端同级的开发规范：

```text
1. AGENTS.md 的「前端」节是强制规则
2. 新页面必须有 Vitest + Playwright
3. API 变更必须更新 OpenAPI 与 generated.ts
4. arch-guard 增加前端边界检查
5. 前端架构变更必须更新本 RFC
6. 旧页面新增功能视为违规
```

未纳入治理的前端代码，不允许合并。
