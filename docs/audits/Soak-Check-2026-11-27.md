# Soak Check — 2026-11-27

## Conclusions

```text
legacy public.claim_cards: legacy_removed (owner decision, backup taken)
audit_events write path:  PASS (transaction rolled back)
M4a empty UUID binding:  BUG FOUND + FIXED
```

## 1. Legacy claims monitor

```text
status = legacy_stale

claims.claim_cards
  count  = 11
  latest = 2026-11-26T05:36:40Z

public.claim_cards
  count  = 11
  latest = 2026-11-23T10:30:18Z
```

判断：

```text
legacy 没有再被写入
digest 不同是因为 current 有后续更新
这不是 dual-write 分叉
```

如果出现：

```text
legacy.latest > current.latest
```

则为 `legacy_written`，必须阻断并排查旧写路径。

## 2. audit_events write smoke

```text
ok=true
written=1
rolled_back=true
```

验证了：

```text
append_audit 能写入 public.audit_events
事务回滚后不留下测试行
```

## 3. M4a bug

发现：

```text
append_audit 把空字符串写入 batch_op_id/task_id uuid 列
PostgreSQL: invalid input syntax for type uuid: ""
```

影响：

```text
M4a 双写此前实际不可用
非 batch / 非 task 事件会失败
```

修复：

```text
event.batch_op_id or None
event.task_id or None
```

测试：

```text
test_audit_event -> 4 passed
empty batch/task bind NULL
```

## 4. 产物

```text
scripts/legacy_claims_monitor.py
scripts/audit_write_smoke.py
tests/test_audit_event.py
docs/audits/Soak-Check-2026-11-27.md
```

## 5. Legacy cleanup（2026-11-27，用户决定不等 14 天）

```text
backup:
  reports/legacy_claims_20261127.dump
  reports/hypothesis_claims_20261127.dump

removed:
  public.claim_card_events
  public.claim_card_evidence
  public.claim_cards

repointed:
  public.hypothesis_claims.claim_id -> claims.claim_cards

removed orphan:
  claim_4214d2059013（已删除的测试 claim）

migrations=86
```

## 6. 二次 legacy 清理（用户确认）

```text
backup:
  reports/legacy_public_claims_20261127.dump

removed:
  public.claim_evidence
  public.claims

kept:
  public.evidence_rows（review 使用，1 行）
  public.rag_evidence（RAG 使用，22 行）

migrations=87
claim_detail -> found
```
