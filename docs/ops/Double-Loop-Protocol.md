# Double-Loop Protocol（P0.12）

## Agent 内环

`BoundedAgentLoop` 只执行一个 Agent，最多 `max_attempts` 次：

```text
execute -> completed -> TaskResult.succeeded
        -> cancelled -> TaskResult.cancelled
        -> failed / exception -> retry until max_attempts
```

每次尝试记录为 `TaskAttempt`。

## Orchestrator 全局环

`decide_task(TaskResult, max_attempts, delegate_agent_id)` 给出确定性动作：

```text
failed + attempts < max -> retry
failed + attempts >= max + delegate -> delegate
failed + no delegate -> stop/failed
awaiting_result -> wait
succeeded / cancelled / delegated -> stop
```

跨 Agent delegation 必须显式传入 `delegate_agent`，不是 Agent 隐藏互相调用。

## 异步 job 结果回传

`AsyncResultInbox` 负责：

```text
register(job_id, task_id, agent_id)
complete(job_id, result=AgentResult)
  -> TaskResult(status, async_job_id, attempts)
```

没有 async result 时返回 failed；未知 job 抛 KeyError。

## 生产异步路径

```text
agent_async task
  -> agent_async_jobs (PostgreSQL, pending)
  -> 任务状态 awaiting_result
  -> 通过现有 POST /api/agent-tasks 提交 agent_async_result task
       input: job_id + target_task_id + result/error
  -> worker 执行 agent_async_result -> DurableAsyncResultInbox.complete()
  -> 任务回到 queued
  -> worker 重新 claim，poll 到结果后完成
```

内存版 `AsyncResultInbox` 保留给协议测试；生产路径使用
`DurableAsyncResultInbox`。外部系统需要通过现有 agent task API 提交
`agent_async_result` 任务写入结果；仓库内提供 reference_clustering 本地 producer：

本地 reference producer：

```text
python scripts/async_agent_producer.py --once --dry-run
python scripts/async_agent_producer.py --once
python scripts/async_agent_producer.py --loop --interval 30
```

producer/worker 共用 `services.agents.builtin.build_agent_registry(extra_agents=...)`；
非 reference adapter 注册后即可走同一 producer 路径，但当前内置 adapter
仍只有 reference_clustering。

它读取 pending `agent_async_jobs`，运行 `ReferenceClusteringAgent`，
再通过现有 agent task API 提交 `agent_async_result`。非 reference
Agent 仍需要各自的外部 producer。
