# 测试空洞清单（DOC-05）

## 路由覆盖

`scripts/check_route_coverage.py` 以 `ARCHITECTURE.json` 端点为分母，
扫描 `tests/test_*.py` 中出现的路径前缀。

```text
route coverage: 368/402 (91.5%)
```

门禁：`--min 0.90`，CI 在 `pr.yml` 的 Unit tests 前执行。

未覆盖的主要前缀：

```text
/<path:path>
/api/arbitration/cases
/api/arbitration/cases/<case_id>
/api/arbitration/cases/<case_id>/action
/api/arbitration/cases/<case_id>/feedback
/api/auth/workspace
/api/bio/data-assets
/api/bio/decision-traces
/api/bio/reviews
/api/claim-proposals/batch-review
/api/data/projects
/api/data/sample
/api/evidence/context
/api/papers/parse
/api/papers/parse_async
/api/rag/audit/conflicts
/api/rag/audit/conflicts.csv
/api/review-projects/import
/api/search/clear_download_history
/api/verify
```

## 零测试服务包

按“包名是否出现在 tests/test_*.py”统计，当前只有：

```text
services/ingest_quality
```

`services/ingest_quality/paragraph_filter.py` 在运行时 0 处 import，
结论：**候选删除**；本批不删，等维护者确认没有外部脚本引用后处理。

## 结论

- 路由覆盖门禁已建立，阈值 90%，当前 91.5%。
- `/api/agent-tasks*` 已由 agent task helper/route 测试覆盖。
- 5 个路由模块的 401/403/400/200 细粒度用例仍未补齐；
  本批只保证“整块路由没有被测试完全遗忘”。
