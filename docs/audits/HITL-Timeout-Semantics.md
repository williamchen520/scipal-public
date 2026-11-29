# HITL 超时语义

> 日期：2026-11-29
> 状态：policy 定义；尚未接入 watch-cron / queue
> 实现：`services/scheduler/hitl_policy.py`

## 1. 默认

```text
waiting_human 超时 -> reject
永不自动 approve
```

原因：

```text
超时无人处理，不等于同意
自动放行会把责任推给系统
```

## 2. 风险分级

| 等级 | 预授权 | 超时 | 队列顺序 |
|---|---|---|---|
| low | 可以预授权 | reject | 3 |
| medium | 不允许 | reject | 2 |
| high | 不允许 | reject | 1 |

“预授权”只表示低风险任务可以跳过等待，不表示自动接受结果。

## 3. 队列

```text
high -> medium -> low
```

高风险先展示，但不会因为等待久而自动通过。

## 4. 提醒

```text
age >= SLA -> notify
age < SLA  -> wait
```

## 5. 状态

```text
waiting_human
  -> approve  -> queued
  -> rerun    -> queued
  -> reject   -> failed
  -> dispute  -> waiting_human
  -> timeout  -> failed  # default reject
```

## 6. 未接入

```text
watch-cron 扫描
通知渠道
真实队列排序
```

当前只提供纯策略和单测，不改调度行为。

## 7. 验收

```text
timeout never auto-approve
low risk preauthorize
high priority first
notify after SLA
```
