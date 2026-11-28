# Refactor: ClaimSnapshotPort

[OVERWRITE_ALLOW]

## Why

M1 治理目标：Publication 不再直接查询 `claim_cards`，所有 claim 读取集中到 Claims 上下文端口。

## Change

```text
add services/claims/snapshot.py
  ClaimSnapshot + get_claim_snapshot + signoff_audit

change services/artifacts/publication.py
  remove core_connection / pg_read / claim_cards query
  use get_claim_snapshot / signoff_audit

add tests/test_claim_snapshot_port.py
```

## Behavior

```text
publication_checks unchanged
publication_record API unchanged
source claim scope/status/text/hash unchanged
```

## Remaining

```text
M1b: persist artifact.source_claim_snapshots
so publication reads frozen snapshots instead of live claims
```
