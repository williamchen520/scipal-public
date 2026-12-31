# SciPal 部署（Linux + Docker Compose）

> 运行/回滚/故障分层见 [docs/RUNBOOK.md](../docs/RUNBOOK.md)。

> 目标：实验室 Linux 服务器，单节点起步；数据留在本机/外挂盘，不把私有数据发到公网。

发布前检查见 [Release Checklist](../docs/ops/Release-Checklist.md)；一键预检：

```bash
python scripts/release_preflight.py
```

## 1. 准备

- Linux 服务器，Docker + Compose；
- 数据目录：
  - `data/`：SQLite、Chroma、索引；
  - `documents/`、`documents_xml/`：论文与 XML；
  - `logs/`；
- GPU 可选；本地模型/解析服务单独部署。

## 1.1 容器用户与挂载权限

运行时镜像创建系统用户 `scipal`（UID/GID `10001`），并以该用户运行
（`Dockerfile`、`Dockerfile.app`、`Dockerfile.base` 最终均为 `USER scipal`）。
entrypoint 拒绝 root 启动，并在 `data/`、`documents/`、`documents_xml/`、`logs/`
不可写时给出 chown 指引。

compose 的命名卷会继承镜像内目录属主；使用宿主机 bind mount 时，需要把宿主目录
交给容器用户（或使用等价的 UID 映射）：

```bash
sudo chown -R 10001:10001 data documents documents_xml logs
```

只读挂载（模型、前端 dist、Caddyfile）不需要写权限。

## 2. 配置

```bash
cp deploy/.env.example deploy/.env
# 编辑 deploy/.env
```

至少设置：

```text
SCIPAL_SECRET_KEY=<长随机字符串>
SCIPAL_AUDIT_HMAC_KEY=<长随机字符串>
SCIPAL_LLM_*=<公网或本地/超算端点>
SCIPAL_AUTH_REQUIRED=1
```

不要把 `deploy/.env` 提交到 Git。

## 3. 启动

```bash
docker compose -f deploy/docker-compose.yml up -d --build
```

访问：

```text
http://<服务器IP>/
```

首次创建管理员：

```bash
docker compose -f deploy/docker-compose.yml exec app \
  python scripts/create_admin.py admin
```

登录：

```text
http://<服务器IP>/login.html
```

## 3.1 文献监控定时任务

compose 会启动独立的 `watch-cron` 服务，每 5 分钟检查一次到期 profile：

```text
python scripts/run_watch_due.py --loop --interval 300
```

手动运行一次：

```bash
docker compose -f deploy/docker-compose.yml exec app \
  python scripts/run_watch_due.py --once
```

查看日志：

```bash
docker compose -f deploy/docker-compose.yml logs -f watch-cron
```

## 4. 数据与备份

数据通过 volume 挂载：

```yaml
./data:/app/data
./documents:/app/documents
./documents_xml:/app/documents_xml
./logs:/app/logs
```

备份：

```bash
bash deploy/backup.sh
# 或
powershell -File deploy/backup.ps1
```

生成：

```text
backups/scipal-<UTC时间>.tar.gz
```

建议：

- 每日备份；
- 备份到另一块盘/NAS；
- 定期恢复演练；
- 备份含私有数据，注意访问权限。

## 5. 网络与安全

- 只开 LAN；远程用 VPN；
- 不要直接把 5000 暴露到公网；
- Caddy 负责反向代理；
- `SCIPAL_AUTH_REQUIRED=1`；
- workspace 隔离由应用层保证；
- 私有数据只允许本地/超算模型端点。

## 6. 当前限制

- 单节点 SQLite，适合 20–30 活跃用户；
- 1000 账号/100 并发需 PostgreSQL + Redis + 多 worker；
- 模型/解析服务需要单独部署；
- 本 compose 不含 GPU 调度。

## 7. 离线 bundle

在联网机器生成：

```bash
python deploy/build_offline_bundle.py --out backups
```

如需带镜像：

```bash
python deploy/build_offline_bundle.py --out backups \
  --images scipal-app:latest,caddy:2
```

产物：

```text
backups/scipal-offline-<UTC>.tar.gz
├─ app/            # 源码 + deploy
├─ images/         # 可选 docker save
├─ install.sh
└─ manifest.json   # 文件 hash 清单
```

目标机器：

```bash
tar xzf scipal-offline-*.tar.gz
bash install.sh
```

说明：

- 不包含 `data/`、`documents/`、模型、`.env`；
- 安装后需编辑 `app/deploy/.env`；
- 镜像方式可减少目标机器构建时间。

### 7.1 校验、升级与回滚（E13）

```bash
python scripts/offline_release.py verify --bundle-dir scipal-offline-<UTC>
python scripts/offline_release.py air-gap --bundle-dir scipal-offline-<UTC>
python scripts/offline_release.py plan-upgrade \
  --current 1.0.0 --target 1.1.0 --backup-path backups/pre-upgrade.dump
```

升级计划包含数据库备份、迁移、启动和 smoke 检查；回滚计划要求数据库备份路径
并恢复上一版本 bundle。环境差异使用 `environment_fingerprint()` 记录 key 与
内容哈希，不返回环境变量原值。

## 8. 后续

- PostgreSQL/Redis 版本；
- systemd/NSSM 备选方案；
- 监控与日志轮转；
- 部署机实际 build 验收。
