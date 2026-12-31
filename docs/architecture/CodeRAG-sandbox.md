# CodeRAG Sandbox（L7）

> 日期：2026-11-17  
> 状态：CLI runner 完成；未接公开 API  
> 目的：在隔离环境跑生成代码的测试，不执行于 app/code-api

---

## 1. 使用

```bash
python scripts/code_sandbox.py \
  --proposal proposal.json \
  --test-module test_proposal \
  --image scipal-app:latest \
  --timeout 60
```

输出：

```text
status=passed/failed/timeout
exit_code
duration_seconds
stdout/stderr
```

---

## 2. 隔离

```text
--network none
--read-only rootfs
--tmpfs /tmp 64m
--memory 512m
--cpus 0.5
--pids-limit 128
--cap-drop ALL
--security-opt no-new-privileges
--user 65534:65534
-v <temp workspace>:/workspace:ro
```

临时 workspace 每次创建、结束删除。

---

## 3. 边界

```text
不挂载仓库源码
不注入环境变量/密钥
默认无网络
不能写 workspace
不自动 apply
```

---

## 4. 实测

合成 proposal：

```text
src/mathmod.py
test_proposal.py
```

结果：

```text
status=passed
exit_code=0
duration=7.31s
Ran 1 test in 0.001s
```

---

## 5. 限制

```text
需要 Docker
镜像必须包含项目依赖
Docker socket 本身是高权限，只适合本地可信用户
不是公开执行服务
timeout 只杀 docker client + container name
```

---

## 6. 下一步

```text
1. 接 /implement/execute（需要审批 token）
2. 按库选择镜像/依赖
3. 限制并发
4. 记录执行事件
```

在接入 API 前，不能宣称“生成代码可在线验证”。

## H5.5 RunnableScriptBundle validation

`code_rag/sandbox_validation.py` 在现有 Docker 隔离边界上增加 bundle 级验证：

```text
校验 bundle hash/id 与 workspace 精确文件集
校验每个文件的 size/sha256，拒绝 symlink 和未列出文件
检查本地镜像（不拉取）及可选 image_digest
检查必需依赖，可选 pyproject extras 默认跳过
执行 bundle run_command 与受影响测试
收集 /artifacts 下的受限 artifact 清单
```

安全约束沿用现有 sandbox：`--network none`、只读 rootfs 与 workspace、
非 root 用户、capability drop、资源限制、无宿主环境变量、无宿主密钥、
不挂载 Docker socket。`artifact_dir` 必须为空且位于 workspace 之外。

返回结果是独立的 `scipal.sandbox_validation.v1` 文档，不修改不可变的
RunnableScriptBundle。显式失败码包括 `dependencies_missing`、
`entrypoint_failed`、`entrypoint_timeout`、`tests_failed`、
`tests_timeout` 和 `tests_not_executed`。

## 7. 独立 worker + API

```text
scripts/sandbox_worker.py
  POST /execute
  GET  /health
  X-SCIPAL-Sandbox-Token
  单并发
```

app 代理：

```text
POST /api/code/libraries/<id>/implement/execute
  approve=true 必须
  proposal + test_module
  SCIPAL_SANDBOX_URL / SCIPAL_SANDBOX_TOKEN
```

实测：

```text
worker direct: passed, 5.72s
app proxy:    passed, 4.79s
```

安全：

```text
app 不持有 Docker socket
只有 worker 持有
worker 应绑定私网/本机并加防火墙
token 只放 env
```

未完成：

```text
并发队列
按库选镜像
执行事件表
```

## 8. 队列与事件

```text
worker 单并发
SCIPAL_SANDBOX_QUEUE_WAIT=30  有界等待
超时 -> 429 busy
```

每次执行追加：

```text
logs/sandbox-events.jsonl
  timestamp / status / exit_code / duration / test_module / image
```

不记录 proposal 内容、源码、密钥。

这不是数据库审计；只是 worker 本地事件日志。

## 9. 按库镜像

```text
GET /api/code/libraries/<id>/environment
  runtime_image / manager / base_version
```

execute 默认：

```text
scipal-app:latest
```

只有显式开启：

```text
SCIPAL_SANDBOX_USE_LIBRARY_IMAGE=1
```

才使用环境里的 runtime_image。

原因：

```text
runtime_image=python:3.12 只是元数据
本机不一定有该镜像/依赖
自动使用会制造假失败
```

## 10. 执行事件审计

```text
code_rag.execution_events
  execution_id / library_id / proposal_id
  status / exit_code / duration_seconds
  test_module / image / workspace_id / error
```

API：

```text
POST /api/code/libraries/<id>/executions
GET  /api/code/libraries/<id>/executions?limit=50
```

`/implement/execute` 成功后自动记录，返回 `execution_id`。

权限：

```text
scipal_code_reader 只额外拥有 execution_events 的 SELECT/INSERT
```

这是审计事件，不是执行授权。

## 11. 部署环境实测（2026-11-17）

```text
app/code-api rebuilt
worker started
/implement/execute:
  status=passed
  execution_id=7bb2e2b98a0e4824bfda1ec7bc784624
  duration=2.62s
DB:
  execution_events row present
```

测试事件已清理。

## 12. 执行统计

```text
GET /api/code/libraries/<id>/executions/stats?days=30
  executions / passed / failed / timeouts
  pass_rate
  median_duration / p95_duration / total_duration
```

不设配额阈值；先有数据再定策略。

## 13. 3 次执行样本（2026-11-17）

```text
executions=3
passed=1
failed=1
timeouts=1
pass_rate=0.3333
median=6.11s
p95=6.33s
total=17.44s
```

结论：

```text
样本太小，不设配额
先观察真实执行分布
超过 30 次/周再定策略
```

测试事件已清理。

## 14. 24h 配额框架

```text
SCIPAL_SANDBOX_24H_LIMIT=0   默认关闭
>0                          按 library 滚动 24h 计数
```

计数来源：

```text
execution_events 最近 24h
```

行为：

```text
达到限额 -> 429 quota exceeded
统计不可用 -> 503 fail closed
```

没有默认数字；配额阈值是产品策略，不是代码常量。
