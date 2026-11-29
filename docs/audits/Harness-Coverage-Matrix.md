# Harness 核心回路覆盖矩阵

> 日期：2026-11-29
> 基线：`dev@355b48b`
> 结论：**不是全覆盖**；当前只有 fixture baseline 和少量策略测试

## 1. 矩阵

| 回路 | 现有断言 | 状态 | 缺口 |
|---|---|---|---|
| H1 定义假说/机制 | 无 | 未覆盖 | hypothesis_versions / based_on_version |
| H2 审阅候选 | 无 | 未覆盖 | accept/reject/defer；proposal 不变 |
| H3 确认 claim 草稿 | 无 | 未覆盖 | claim draft + 至少 1 evidence |
| H4 个人评估 | 无 | 未覆盖 | working_supported/refuted/inconclusive |
| H5 证据仲裁 | `baseline_arbitration_case_decision` | 部分 | 只锁 decision/status/audit |
| HITL 状态机 | `baseline_hitl_review_transition` + `test_hitl_timeout_policy` | 部分 | 真实 DB 迁移未覆盖 |
| Scope Gate | 无 | 未覆盖 | working -> formal 阻断 |
| Publication Gate | 无 | 未覆盖 | formal + accepted + sources |
| Bio Artifact | `bio_artifact_contract` | 有 | schema / audit |
| Bio Failure | `bio_failure_contract` | 有 | code / retryable |

## 2. 现有 baseline

```text
services/harness/baselines.py
  BASELINE_VERSION = 2026-11-28.1

core:
  baseline_arbitration_case_decision
  baseline_claims_formal_gate
  baseline_hitl_review_transition

bio:
  bio_artifact_contract
  bio_failure_contract
```

注意：

```text
这些是 fixture contract baseline
不是真实 DB 执行快照
```

## 3. 结论

```text
关键回路未全覆盖
W3.1 只能算“开始”
不能对外声称“Harness 覆盖核心回路”
```

## 4. 下一步

```text
每条回路至少一条断言：
  H1/H2/H3/H4/H5
  scope gate
  publication gate
优先使用真实 service 调用，逐步替换 fixture
```
