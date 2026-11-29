# Audit Events 回放报告

> 日期：2026-11-29
> 基线：`dev@355b48b`
> 范围：claim promote、仲裁判定、发布
> 结论：**回放阻塞：audit_events = 0**

## 1. 数据快照

```text
public.audit_events            0
claims.claim_cards            11
arbitration.cases              0
publication.artifact_manifest 12
```

## 2. 三类操作

| 操作 | 数据 | 可回放 |
|---|---|---|
| claim promote | 11 claims | 否：无 audit_events |
| 仲裁判定 | 0 cases | 否：无数据 |
| 发布 | 12 artifacts | 否：无 audit_events |

## 3. 原因

```text
audit 写入函数存在（services/governance/audit.py）
但当前库没有 audit_events
claim/仲裁/发布路径没有完整写入
```

## 4. 回放定义

```text
给定 subject_id：
  audit_events 按时间排序
  from_state -> to_state
  actor / reason / evidence_refs
  与 claim/artifact 当前状态对账
```

当前无事件，无法做。

## 5. 缺口

```text
claim promote 未写 audit
仲裁 decision 未写 audit
publication accept 未写 audit
没有 replay CLI
```

## 6. 下一步

```text
1. 三类操作补事件埋点
2. 增加 replay CLI
3. 用真实 subject 回放
4. 断点必须显式失败
```

本报告是“不能回放”的证据，不是通过报告。
