# S4 红队式发布审计

> 日期：2026-11-15  
> 性质：授权范围内的本地红队审计，非外部扫描  
> 结论：**发布阻断**。仍有 1 个 P0、3 个 P1

---

## 1. 执行摘要

已完成的检查：

```text
认证/授权端点探测
默认凭据验证
签名 URL 密钥
SSRF 重定向
最小权限 DSN
登录限速
备份加密
ParadeDB 暴露
容器端口
全量回归
```

结论：

```text
P0 默认管理员口令仍有效
P0 签名 URL 默认密钥已修
P1 旧明文备份仍在
P1 ParadeDB 仍对外暴露且密码弱
P1 备份恢复未演练
P2 TLS / body limit / CSRF 仍需处理
```

---

## 2. P0

### P0-1 默认管理员口令（已轮换）

原验证：

```text
POST /api/auth/login username=ui_admin + 仓库默认口令 -> 200
```

整改：

```text
scripts/rotate_admin_password.py --username ui_admin
新口令 -> G:/sciPal_deploy/secrets/ui_admin.password
旧默认口令 -> 401
新口令 -> 200
```

仓库脚本和文档中的明文默认口令已移除/替换。

### P0-2 签名 PDF URL 使用硬编码默认密钥（已修并部署）

原代码：

```text
DEFAULT_SECRET = "scipal-dev-secret"
```

任何人可伪造 `?token=&expires=`。

修复：

```text
优先 SCIPAL_URL_SECRET
否则 SCIPAL_SECRET_KEY
两者都没有 -> fail closed
```

测试：

```text
tests.test_pdf_signed 6 passed
```

已部署环境 `SCIPAL_SECRET_KEY` 已设置，修复后可用。

---

## 3. P1

### P1-1 旧明文备份（已加密）

```text
3 个 tar.gz + corpus dump
-> AES-256-CBC 加密
-> 逐份解密 SHA256 校验
-> 已删除明文
```

口令：

```text
G:/sciPal_deploy/secrets/backup.passphrase
```

注意：备份目录仍应限制 ACL。

### P1-2 ParadeDB 暴露 + 弱口令（已修复）

```text
127.0.0.1:5434 -> 5432
POSTGRES_PASSWORD 改为部署 secret
密码已轮换
容器已重建
```

### P1-3 备份恢复演练（数据恢复通过）

```text
corpus 数据恢复：
  papers      13,201
  paragraphs 410,270
  sentences  1,780,306

临时库恢复后已删除
```

未计时 HNSW 索引重建；这是剩余 RTO 风险。

### P1-4 SSRF 重定向（已修）

原实现 `allow_redirects=True`，只检查最终 URL；中间跳转可先连内网。

修复：

```text
allow_redirects=False
逐跳 _safe_url()
最多 5 跳
```

测试：

```text
tests.test_online_ingest 5 passed
```

---

## 4. P2 加固

```text
HSTS 头已加入 Caddy
body limit = 128MB
cookie HttpOnly + SameSite=Lax
cookie Secure 由 SCIPAL_SESSION_COOKIE_SECURE 控制，默认 0（本地 HTTP）
CSRF 仍依赖 SameSite，无 token
HTTP :80 未强制跳转 HTTPS
HNSW 索引重建 RTO 未计时
```

## 5. 干净全量构建（完成）

```text
scipal-app:clean 11.7GB
最终 latest = clean + 当前代码/P2
1278 tests OK (skipped=20)
```

## 6. 部署漂移（已修）

生产 compose 原来：

```text
build.context: ..
-> G:/sciPal_deploy 旧源码
```

镜像曾运行旧代码。已：

```text
build.context: D:/sciPal
部署当前 dev 增量镜像
```

## 7. 已确认修复

```text
POST /api/ingest 无 token -> 401
POST /api/embed 无 token -> 401
GET /api/papers 无 session -> 401
GET /api/abstracts 无 session -> 401
GET /api/health -> 200
```

登录限速：

```text
5 次失败 / 300s
```

数据库角色：

```text
core_app
corpus_reader
corpus_writer
```

应用不再使用 superuser 作为主 DSN。

---

## 8. 回归

```text
Ran 1277 tests
OK (skipped=20)
```

---

## 9. 发布门禁

```text
PASS: ui_admin 已轮换
PASS: 旧明文备份已加密
PASS: ParadeDB 本机绑定 + 密码轮换
PASS: corpus 数据恢复演练
PASS: 签名 URL / SSRF
PASS: 部署镜像来自当前 dev
WARN:  TLS / cookie Secure / body limit / HNSW 索引 RTO
```

结论：

```text
P0/P1 整改完成
可进入发布候选
P2 作为已知风险接受或继续修
```

---

## 10. 文件

```text
services/security/signed_url.py
services/online/ingest.py
tests/test_pdf_signed.py
tests/test_online_ingest.py
deploy/docker-compose.yml
scripts/rotate_admin_password.py
docs/security/S4-red-team-audit.md
```
