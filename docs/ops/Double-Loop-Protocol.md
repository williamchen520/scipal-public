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
