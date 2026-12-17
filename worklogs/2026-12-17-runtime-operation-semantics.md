# Runtime Operation / Effect Semantics

## 需求

按 Personal 计划 P0.21–P0.23 落地运行时副作用语义：

```text
Task / Attempt / Operation / Receipt 分离
Operation 级幂等
ToolContract / AgentManifest effect 声明
worker retry 分类
```

进度门禁 G1–G3 已在计划中关闭；HPC runner 与 Operation 的完整接线仍为后续工作。

## 改动

- `services/runtime/tool_contracts.py`
  - 增加 effect 字段校验与 `require_effects`。
  - 新契约要求声明 effect；旧契约缺少 effect 时保持历史 hash 兼容。
- `services/agents/contracts.py`
  - `AgentManifest` 增加 effect 字段；legacy 默认 `unknown`。
- `services/runtime/operations.py`
  - 新增 OperationRegistry：持久化 Operation、attempt、receipt；对同一 `(workspace_id, idempotency_key)` 复用旧 Operation；不同 request hash 报冲突。
- `deploy/sql/129_runtime_operations.sql`
  - 新增 `runtime_operations`、`runtime_operation_attempts`、`runtime_receipts` 及唯一幂等索引。
- `services/scheduler/retry.py` + `worker.py`
  - 区分 transient / permanent / unknown_outcome / side_effect_conflict；
  - 只有 transient 才自动重试；unknown outcome 不自动 retry。
- 测试：
  - `tests/test_bio_tool_contracts_routes.py`
  - `tests/test_agent_contracts.py`
  - `tests/test_runtime_operations.py`
  - `tests/test_scheduler_worker.py`

## 证据

```text
受影响测试：77 tests OK
全量 unittest：2455 tests，1 failure + 8 errors
失败原因：当前环境缺少 SCIPAL_CORE_DSN；code source ingest 返回 503
与本次改动模块无直接关系，PR 中保留原始结果

migration_status --check: migrations=130 errors=0 OK
validate_arch.py: OK
spec_compile.py --check: CONTRACT_OK
schema_migration_guard.py: SCHEMA_MIGRATION_GUARD_OK
contract_duplicate_guard.py: contract_collisions=0
capability_guard.py: capabilities=18 errors=0
codemap/code-graph/routes check: up to date
```

## 风险

```text
1. New ToolContract create now requires effect fields; existing UI/API callers need to send them.
2. Existing contracts without effect fields remain hash-compatible but unclassified (unknown).
3. OperationRegistry is storage-level; HPC/site runners are not yet wired to it.
4. Slurm has no native idempotent submit; unknown outcome fallback is required.
5. Operation status transitions are conservative; compensation is not automated.
```

## 未完成

```text
HpcBioRunner / SiteRunner 与 OperationRegistry 接线
HPC submit 超时后的查询/对账实现
operation API / UI
```
