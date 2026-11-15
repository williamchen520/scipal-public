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

### P0-1 默认管理员口令仍可登录（未修复）

验证：

```text
POST /api/auth/login
username=ui_admin
password=仓库脚本/文档中的默认值
-> 200
```

影响：

```text
任何拿到仓库或文档的人可直接登录管理端
```

仓库中仍有：

```text
eval/s1_internal_eval.py
eval/s1_failure_taxonomy.py
docs/实验-代码RAG-A-UI.md
```

默认口令明文。

必须：

```text
python scripts/rotate_admin_password.py --username ui_admin
```

然后把新口令放入部署 secret，不要写回仓库。

### P0-2 签名 PDF URL 使用硬编码默认密钥（已修）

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

### P1-1 旧明文备份仍在（未修复）

```text
G:/sciPal_deploy/backups/scipal-db-20261106-*.tar.gz
约 426 MB/份
```

当前备份脚本已要求 `SCIPAL_BACKUP_PASSPHRASE`，但旧文件没有加密。

必须：

```text
删除或迁移到加密归档
确认没有 password_hash / 用户数据暴露
```

### P1-2 ParadeDB 对外暴露 + 弱口令（部分修复）

当前：

```text
0.0.0.0:5434 -> 5432
POSTGRES_PASSWORD: scipal_g0
```

已改 compose：

```text
127.0.0.1:5434
```

但仍需：

```text
重建容器使绑定生效
轮换 ParadeDB 密码
不要使用 scipal_g0
```

### P1-3 备份恢复未演练

```text
core 恢复通过
corpus 全量恢复曾中断
```

发布前必须做一次完整恢复演练，并记录 RTO/RPO。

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

## 4. P2

```text
Caddy :80 仍直接反代，无 HSTS/强制 HTTPS
session cookie 未强制 Secure
无全局请求体大小限制
旧 evidence/P6 测试 fixture 仍带默认值
```

---

## 5. 已确认修复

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

## 6. 回归

```text
Ran 1277 tests
OK (skipped=20)
```

---

## 7. 发布门禁

```text
BLOCK: 轮换 ui_admin 口令
BLOCK: 迁移/删除旧明文备份
BLOCK: 重建 ParadeDB 本机绑定并轮换密码
BLOCK: 完成 corpus 恢复演练
WARN:  TLS / cookie Secure / body limit
```

结论：

```text
代码层 P0-2、P1-4 已修
发布仍被 P0-1 和 P1-1/P1-2/P1-3 阻断
```

---

## 8. 文件

```text
services/security/signed_url.py
services/online/ingest.py
tests/test_pdf_signed.py
tests/test_online_ingest.py
deploy/docker-compose.yml
scripts/rotate_admin_password.py
docs/security/S4-red-team-audit.md
```
