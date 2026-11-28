# 审计指标

> 日期：2026-11-18  
> 状态：脚本完成；当前数值为 smoke，不是论文证据  
> 代码：`services/audit/metrics.py` / `scripts/audit_metrics.py`

---

## 1. 指标

```text
ledgers
claims
evidence
cited_evidence
high_priority
uncited_claims
actions
errors
audit_yield_per_100_ledgers
review_burden_actions_per_ledger
closure_rate
high_priority_rate
uncited_claim_rate
```

定义：

```text
audit_yield = errors / ledgers * 100
review_burden = actions / ledgers
closure_rate = closed / (closed + unresolved)
high_priority_rate = high / evidence
uncited_claim_rate = uncited_claims / claims
```

---

## 2. PG 模式

```text
SCIPAL_AUDIT_PG=1
  -> audit_ledger / audit_event / audit_error
```

不再读 JSONL。

## 3. 当前 smoke 数据（12 ledgers，旧 JSONL）

```text
ledgers 12
claims 55
evidence 120
cited_evidence 93
high_priority 25
uncited_claims 9

actions 2
errors 5
  triaged 1
  closed 2
  repaired 2

audit_yield_per_100_ledgers 41.67
review_burden_actions_per_ledger 0.17
closure_rate 1.0
high_priority_rate 0.2083
uncited_claim_rate 0.1636
```

不能写：

```text
审计闭环已经证明有效
closure_rate 1.0 代表系统可靠
```

因为：

```text
12 条 ledger 是 smoke
5 个 error 是手工测试
没有真实科研人员使用
```

---

## 3. 用途

```text
监控审计负担
比较 BO 前后 review_burden
看 high_priority / uncited 是否下降
看 unresolved 是否被隐藏
```

---

## 4. 一句话

```text
指标不是论文结论
指标是检查审计回路有没有被绕过的仪表盘
```

## 5. PG smoke（2026-11-18）

```text
ledgers 9
claims 8
evidence 32
high_priority 5
errors 6
  detected 3
  repaired 2
  triaged 1
actions 7
audit_yield / 100 66.67
review_burden 0.78
closure_rate null（尚无 closed/unresolved）
```

边界同前：smoke，不是论文有效性证据。

## 6. 首次真实 closure（2026-11-18）

```text
closed 200
verification_ok True
diff claims changed=['cl_1']; evidence 6->6

closure_rate 0.5
  closed 1
  unresolved 1
```

说明：

```text
worker 只重写目标 claim
其他 claim 未引用 -> 关闭被拒绝
修正后单 claim 重写 -> verification ok -> closed
```

这是 smoke，不是有效性结论。

## 7. 部署版闭环（2026-11-18）

```text
container worker job 7
  -> new ledger ans_c583bd165636
  -> error repaired
  -> verified
  -> closed 200 verification True

errors 8
  closed 2
  unresolved 1
closure_rate 0.6667
```

说明：

```text
部署镜像包含 verification gate
worker 不是只在本地跑通
```
