# SciPal Web (Vue 3)

## 开发

```bash
cd web
npm ci
npm run dev
```

Vite 代理 `/api` 到 `http://127.0.0.1:5000`，开发期保持同源 cookie。

## 构建

```bash
npm run build
```

产物在 `web/dist`，由生产 Caddy 的 `app.<domain>` 静态托管；
API 在 `api.<domain>`，见 `docs/architecture/vue3-adapter-rfc.md`。

## 测试

```bash
npm test          # Vitest
```

Playwright E2E 在 `frontend/e2e`，后续会迁到 `web/e2e`。

## 边界

- 只有 `src/api/client.ts` 可以 fetch。
- `dist/` 与 `node_modules/` 不提交。
- 不允许直接改旧 `frontend/*.html` 来加新功能。
