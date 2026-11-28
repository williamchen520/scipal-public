# Development Model v2

> 日期：2026-11-16  
> 触发点：>100k 行，人脑无法同时掌握全局与细节  
> 原则：人审决策/风险，机器验契约/影响/测试  
> 定位：**团队版（Advanced）**；单人请用 [Solo-Lite](Development-Model-Solo-Lite.md)  
> 备份：[Advanced 备份](Development-Model-v2-Advanced.md)

---

## 1. 目标

```text
从“任务 -> 代码 -> 人逐 PR 审”
到“领域 -> 契约 -> 变更 -> 证据 -> 合并”
```

---

## 2. 计划表

| ID | 工作 | 产出 | 状态 |
|---|---|---|---|
| D0 | 领域所有权 + 公开契约 | `domain-ownership.md` | 完成 |
| D1 | staging + 迁移/回滚 | staging compose + migration gate | 本地 staging + 登录 smoke 完成 |
| D2 | 一任务一 worktree + merge queue | 脚本/工作流完成，仓库设置待开 |
| D3 | 契约级变更影响 | impact analysis v2 | 完成 |
| D4 | 指标 | lead time / 失败率 / 回滚时间 | 工具完成，事件待接 |

---

## 3. D0 领域

```text
platform
literature
code_rag
review
data
frontend
```

每个领域必须有：

```text
owner
公开契约
允许依赖
禁止依赖
验收测试
失败模式
```

详见 `domain-ownership.md`。

---

## 4. D1 staging

最小要求：

```text
独立 compose 项目名
独立数据库/索引
迁移版本可查询
一键回滚
不接触生产数据
```

不追求完整 K8s。

---

## 5. D2 并行

```text
一个任务一个 worktree
一个领域一个分支
禁止两个 agent 改同一文件
merge queue 串行合并
```

---

## 6. D3 影响分析

从：

```text
changed files -> modules/tests/routes
```

扩到：

```text
changed contract -> affected domains -> required tests
```

---

## 7. D4 指标

```text
lead time
PR size
change failure rate
rollback time
test duration
```

不看 LOC。

---

## 8. 非目标

```text
不加大型会议流程
不追求 100% 覆盖率
不让 agent 自由重构
不并行改同一模块
```

## 9. D0 结果

```text
6 domains
docs/architecture/domains.json
scripts/check_domains.py --strict
domains=6 errors=0
```

接入：

```text
local_gate.ps1
arch-guard.yml
tests/test_domains.py
```

下一步 D1 staging。

## 10. D1 骨架

```text
deploy/docker-compose.staging.yml
deploy/.env.staging.example
scripts/staging.ps1
deploy/migrations.lock.json
scripts/migration_status.py
```

验证：

```text
docker compose config OK
migrate: migrations=59 errors=0
```

未完成：

```text
独立 staging 库
自动 apply
staging smoke
```

## 11. D2 结果

```text
scripts/worktree.py new/list/remove
.github/workflows/merge-queue.yml
merge_group -> local_gate
```

实测：

```text
new d2-smoke -> worktree + task/d2-smoke
remove --branch -> 清理成功
```

未完成：

```text
GitHub branch protection 开 merge queue
```

## 12. D3 结果

```text
changed/affected domains
contract surfaces: api/domain/schema/auth
required tests
```

示例：

```text
tenancy -> platform + literature + code_rag
domains.json -> 6 domains + all domain tests
```

下一步 D4 指标。

## 13. D4 结果

```text
scripts/dev_metrics.py
PR size sample
lead time
label-based failure rate
test duration/rollback 未推断
```

一次 30 天结果：

```text
merged_prs=998
size_sample=20 median=223
median_lead_time=0.04h
failure_rate=0.0 (label only)
```

## 14. D4.1/D4.2

```text
run_tests.py -> artifacts/test-duration.json
deploy_events.py -> logs/deploy-events.jsonl
dev_metrics.py -> duration + rollback metrics
```

CI 已接入 timed tests；部署/回滚事件仍需实际记录。
