# Schema Migration Soak Plan

日期：2026-11-27
范围：Claims / Publication 物理 schema 迁移后的观察期
状态：`soaking`

## 1. 当前状态

```text
claims.claim_cards
claims.claim_card_evidence
claims.claim_card_events

publication.artifact_manifest
publication.artifact_revisions
publication.artifact_manifest_events
publication.viewpoint_entries
publication.viewpoint_index
publication.viewpoint_outbox
```

旧表仍在：

```text
public.claim_cards / lib_ws_default.claim_cards
public.artifact_manifest
lib_ws_default.viewpoint_entries
```

## 2. 观察期规则

```text
不删 legacy 表
不写 legacy 表
不新增未限定表名引用
所有新代码必须使用 claims.* / publication.*
```

## 3. 退出条件

至少满足：

```text
连续 14 天无 schema 相关 500
全量测试通过
schema_migration_guard 无新增违规
真实 DB smoke 通过
无需要回滚的线上问题
```

## 4. 监控

### 4.1 schema 存在性

```sql
SELECT to_regclass('claims.claim_cards');
SELECT to_regclass('publication.artifact_manifest');
```

### 4.2 行数一致性

```sql
SELECT count(*) FROM claims.claim_cards;
SELECT count(*) FROM lib_ws_default.claim_cards;

SELECT count(*) FROM publication.artifact_manifest;
SELECT count(*) FROM public.artifact_manifest;
```

### 4.3 新表写入

```sql
SELECT count(*) FROM claims.claim_card_events;
SELECT count(*) FROM publication.artifact_manifest_events;
```

### 4.4 旧表写入

旧表计数应停止增长；如果增长，说明仍有权路径未迁移。

## 5. 回滚

```text
Claims:
  move claims.claim_cards / evidence / events back to lib_ws_default
  recreate claims views

Publication:
  move six publication tables back to public / lib_ws_default
  restore search_path to public
```

回滚前必须先确认没有新表写入。

## 6. 守门器

```bash
python scripts/schema_migration_guard.py
```

检查运行时 Python 中是否新增未限定的 legacy 表引用。

允许的例外：

```text
services/claims/            通过 claims search_path
services/artifacts/manifest.py  通过 publication _pg()
services/proposals/viewpoint_outbox.py 通过 publication search_path
```

## 7. 清理条件

```text
soak 期满
旧表计数不再增长
guard 无新增违规
人类批准 legacy cleanup PR
```
