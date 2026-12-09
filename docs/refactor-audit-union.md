# 审计面板 UNION ALL 重构

[OVERWRITE_ALLOW]

`services/audit/human_actions.py::collect` 由 5 条独立 SELECT 改为单条 UNION ALL。
接口与返回结构不变，测试仍覆盖 normalize_action；这是 PERF-05 要求的查询重构。
