# 预印本 Artifact 说明

> 版本：`0.1.3-research-preview`  
> 日期：2026-11-18  
> 性质：research preview，不是生产服务

---

## 1. 包含什么

```text
SciPal 基座
插件 SDK
audit ledger（PostgreSQL）
outbox + worker
审计 UI
合成审计样例
测试与迁移
```

论文底稿：

```text
docs/papers/P1-Platform-MCP-SDK.md
docs/papers/P2-Audit-First-Retrieval.md
docs/papers/P3-CodeRAG-Benchmark.md
docs/papers/Negative-Results-Index.md
```

---

## 2. 不包含什么

```text
生产数据
订阅论文全文
模型权重
API key / secrets
私有 workspace
```

---

## 3. 一键复现

```bash
cp deploy/.env.example deploy/.env
docker compose -f deploy/docker-compose.yml up -d --build
```

健康检查：

```bash
curl http://127.0.0.1:5000/api/health
```

至少配置：

```text
SCIPAL_CORE_DSN
SCIPAL_AUTH_DSN
SCIPAL_PG_CORPUS_DSN
```

否则测试会在 `corpus_connection()` 处失败，这是环境问题，不是代码失败。

测试：

```bash
python -m unittest discover -s tests -p "test_*.py"
```

迁移：

```bash
python scripts/migration_status.py --check
```

---

## 4. 审计样例

```text
examples/audit-ledger-sample.json
```

内容：

```text
synthetic query / claims / evidence
source_ref.version = demo-corpus-v1
config_id = demo-config-v1
```

说明：

```text
全部为合成数据
不含真实论文或患者信息
```

---

## 5. 审计闭环演示

```text
QA -> ledger
review action -> error/outbox
worker -> evidence-constrained rewrite
new ledger -> repaired
verified -> closed
```

关闭由服务端验证：

```text
verify_ledger(revision).ok
diff_ledgers(parent, revision)
```

---

## 6. 已知限制

```text
S1 只有 50 题
真实使用数据不足
P1 外部用户试用未完成
P3 任务集只有 fixture
关系图谱已 frozen
```

---

## 7. 许可证

```text
AGPL-3.0-or-later
```

见：

```text
LICENSE
CITATION.cff
```

---

## 8. 引用

```text
CITATION.cff
```

版本 tag 在发布时创建。

## 9. 干净树复现（2026-11-18）

从 dev 创建临时 worktree，加载全部 DSN 后执行：

```text
local_gate OK
migrations 61 / 0 errors
routes 316 / 316
tests 1478 OK (22 skipped)
```

首次失败原因：

```text
只设置了 core DSN
缺少 SCIPAL_PG_CORPUS_DSN
另有 1 个未提交测试
```

结论：

```text
artifact 可复现
但 env 清单必须完整
```

## 10. 容器化测试限制（2026-11-18）

已验证：

```text
release image 可启动
/api/health 200
PG audit worker 可运行
```

未通过：

```text
容器内全量 unittest
```

原因：

```text
测试备份用例依赖 SQLite 测试运行时
部分测试依赖 host fixture / 路径
生产 env 的 SCIPAL_SQLITE_RUNTIME=0 与测试冲突
```

结论：

```text
发布验证以 clean host worktree 为准
容器验证以服务 smoke 为准
不声称容器内全量测试通过
```


## 11. 发布前运行时契约门禁（2026-11-20）

默认 CI 只跑静态契约。发布前必须在部署环境跑真实 Flask app 契约：

```bash
python scripts/runtime_contract_check.py
```

需要：

```text
SCIPAL_AUTH_DSN
SCIPAL_CORE_DSN
SCIPAL_PG_DSN
```

退出码：

```text
0 = app 路由 = ARCHITECTURE.json
1 = 不一致或 validator 失败
2 = 缺少 DSN，不算通过
```

当前验证：

```text
json_routes=316
app_routes=316
errors=0
```

不把部署 DSN 放进 GitHub Actions；等 app factory 可无 DSN 导入后再考虑 CI。
