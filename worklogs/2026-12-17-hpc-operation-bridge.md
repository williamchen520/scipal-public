# HPC Operation Bridge

## 需求

完成 P0.22 的 HPC 接线：HpcBioRunner 在提交外部作业前预留 Operation，
提交后保存 receipt；提交异常或目录不完整时先查询 scheduler，查不到才进入
unknown_outcome；run_worker 按错误类别决定 retry。

## 改动

- `services/runtime/hpc_runner.py`
  - `HpcScheduler.find(job_name)`；Slurm 使用 `squeue -n` / `sacct --name`。
  - `HpcBioRunner` 支持可选 `OperationRegistry`。
  - 提交前 create_or_get，标记 dispatched；成功后 committed + receipt。
  - 已有 Operation committed 时直接复用 receipt。
  - submit 失败 / 目录不完整时先 find；查不到才 unknown_outcome。
- `services/runtime/run_worker.py`
  - retry_or_fail 使用 transient / permanent / unknown_outcome 分类；
    unknown outcome 不自动重试。
- `services/scheduler/retry.py`
  - 识别异常对象的 `code=unknown_outcome` / `side_effect_conflict`。
- 测试：HPC Operation 预留/提交/复用、submit 失败后 recover、unknown outcome 分类。

## 证据

```text
51 affected tests OK
full suite: 2460 tests, 1 failure + 8 errors (same env failures: SCIPAL_CORE_DSN / code API 503)
validate_arch OK
spec_compile CONTRACT_OK
schema_migration_guard OK
contract_duplicate_guard collisions=0
generated codemap/code-graph/routes up to date
```

## 风险 / 未完成

```text
HpcConfig.operations is optional; production wiring must pass it.
TES still has no name-based query implementation.
SiteRunner is not wired to OperationRegistry yet.
Operation status transitions remain conservative.
```
