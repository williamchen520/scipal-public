# Code Index Freshness（P2.1）

`created_at` 只表示快照创建时间，不表示索引已被验证。P2.1 增加独立表：

```text
code_rag.code_revalidations
  library_id / snapshot_id / commit_sha
  status: fresh | stale
  verified_by / reason / verified_at
```

## 标记已验证

```bash
python scripts/code_freshness.py \
  --library-id lib_mytool --mark-verified --actor owner \
  --reason "rechecked source commit"
```

当前 active snapshot 会被记录 latest revalidation。

## 标记需要 reindex

```bash
python scripts/code_freshness.py \
  --library-id lib_mytool --mark-stale --actor owner --reason "force reindex"
```

随后显式执行 code sync / reindex；`created_at` 不会被修改。

## 状态

```bash
python scripts/code_freshness.py --max-age-days 30
```

判定：

```text
fresh       latest.status=fresh，snapshot/commit 匹配，verified_at 未超龄
stale       latest.status=stale / commit mismatch / 超龄
unverified  没有 revalidation 记录
```

`needs_reindex` 为 true 时代表 `stale` 或 `unverified`。
