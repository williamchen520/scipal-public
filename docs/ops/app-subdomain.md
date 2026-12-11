# app/api 子域部署

## 构建

```bash
cd web
npm ci
npm run build
```

产物：`web/dist`。

## Caddy

`deploy/Caddyfile` 使用两个 host：

```text
SCIPAL_APP_HOST=app.example.com
SCIPAL_API_HOST=api.example.com
```

- app 站点：`root /srv/web`，SPA fallback，CSP
- api 站点：反代 `app:5000`，CORS 只允许 app 源
- compose 挂载 `../web/dist:/srv/web:ro`

首次部署：

```bash
cp deploy/.env.example deploy/.env  # 或更新现有 .env
# 设置 SCIPAL_APP_HOST / SCIPAL_API_HOST
docker compose -f deploy/docker-compose.yml up -d caddy
```

## CSRF

默认关闭；生产子域部署打开：

```text
SCIPAL_CSRF_REQUIRED=1
```

行为：

```text
GET /api/* 设置 scipal_csrf cookie（非 HttpOnly）
写请求必须带 X-CSRF-Token
Bearer / 内部 token 调用豁免
/api/auth/login、/api/auth/logout 豁免
```

前端 `web/src/api/client.ts` 自动从 cookie 读取并带头。

## 本地验证

```bash
curl -I http://app.localhost
curl -I http://api.localhost/api/health
```
