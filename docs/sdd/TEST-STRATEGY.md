# 测试策略：SQLite fakes 与真实 PG 通道

## SQLite fakes

`tests/__init__.py` 在导入时把租户、实验、ingest task/writer 等适配器切到 SQLite fake。
这样大多数单元测试不依赖 Docker/PG，但**不能证明 SQL 在真实 PG 上可执行**。

## 真实 PG 通道

`tests/test_real_pg_channel.py` 在设置 `SCIPAL_CORE_DSN` 或 `SCIPAL_PG_DSN` 时执行：

```text
core_connection() -> SELECT 1
```

CI 的自托管 runner 有 DSN，因此这条会真实执行；本地无 DSN 时明确 skip。

## 约束

- 新的 PG 专属行为测试必须 `skipUnless` DSN，不能静默回退 SQLite。
- SQLite fake 只用于纯逻辑/编排测试。
- 迁移、行锁、事务、审计链只能在真实 PG 测试中验证。
