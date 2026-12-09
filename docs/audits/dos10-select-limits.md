# DOS-10 SELECT LIMIT 清点

## 口径

`scripts/audit_select_limits.py` 扫描 `services/`、`routes/`、`build_db/` 的 SQL 字符串常量：

- 含 `SELECT ... FROM`
- 不含 `LIMIT`
- 排除 `SELECT COUNT(...)` 聚合
- 排除 INSERT/UPDATE/DELETE

这是**候选清单**，不是全部真实缺陷：部分查询在主 SQL 后追加 `LIMIT`，或以主键/唯一键点查，不会物化大结果集。

## 基线

```text
DOS10_SELECTS_WITHOUT_LIMIT=527
```

## 本轮已处理

```text
services/protocols/pg_read.py
  protocol steps LIMIT 1000
services/evidence/reanchor.py
  sentence 候选 LIMIT 500
services/audit/human_actions.py
  单条 UNION ALL + LIMIT 1..5000
services/arbitration/store.py
  list_cases LIMIT 500
  events LIMIT 1000
```

索引：

```text
deploy/sql/098_perf05_indexes.sql
```

## 结论

```text
请求路径上最明显的高基数列表查询已加上限；
527 条候选仍需逐条判定“点查/批量维护/导出/真正无界”。
不把候选数当作缺陷数。
```

## 下一步

按 `services/search`、`services/review`、`services/imports` 三个高流量域逐域清点，优先处理
`fetchall()` 后 Python 过滤、`WHERE ... LIKE '%x%'`、以及无 workspace 条件的列表查询。
