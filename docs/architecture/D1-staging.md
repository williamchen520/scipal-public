# D1 Staging 运行手册

> 日期：2026-11-16  
> 状态：骨架完成；实际 staging 环境待独立库/凭据  
> 原则：staging 不接触生产数据

---

## 1. 隔离

```text
compose 项目名   scipal-staging
app 端口         127.0.0.1:5001
paradedb 端口    127.0.0.1:5435
卷               staging_*（独立）
数据库名         scipal_staging_*
```

配置：

```text
deploy/docker-compose.staging.yml
deploy/.env.staging.example
deploy/.env.staging（本地生成，不提交）
```

---

## 2. 启动

```powershell
Copy-Item deploy/.env.staging.example deploy/.env.staging
# 填入 staging DB/凭据
.\scripts\staging.ps1 -Action config
.\scripts\staging.ps1 -Action up
.\scripts\staging.ps1 -Action status
```

首次启动前需要：

```text
创建 scipal_staging_core / _rebuild / _code
创建 scipal_staging_g0
应用 staging schema
```

---

## 3. 迁移版本

```powershell
.\scripts\staging.ps1 -Action migrate
```

即：

```text
scripts/migration_status.py --check
```

锁文件：

```text
deploy/migrations.lock.json
59 个 SQL 文件 + sha256
```

注意：

```text
lock 只证明脚本未漂移
不代表 staging 已应用
staging 记录需用 --dsn ... --record
```

---

## 4. 回滚

```powershell
# 停服务，保留卷
.\scripts\staging.ps1 -Action down

# 删 staging 卷，重置环境
.\scripts\staging.ps1 -Action reset
```

`reset` 只删 `scipal-staging_*` 卷；生产容器/卷不受影响。

---

## 5. 安全闸

`staging.ps1` 启动前检查：

```text
SCIPAL_ENV=staging
所有 DSN 必须包含 scipal_staging_
禁止 SCIPAL_ENV=production
```

不满足直接退出。

---

## 6. 当前限制

```text
没有自动建库
没有自动 apply 全部 SQL
没有 staging CI
没有真实 staging 运行记录
```

下一步：

```text
D1.1 独立 staging DB
D1.2 apply/migrate 自动化
D1.3 staging smoke test
```
