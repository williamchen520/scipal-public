# Scanpy + HPC 执行验证与分层抽样计划（v0.1）

> 日期：2026-12-15  
> 状态：executing；S0–S3 done；S4 in progress（S4.0 done）  
> 机器可读：`02-scanpy-workflow-validation-plan.json`  
> 前置：`00-execution-plan`（B0–B9 done）；`01-product-workbench-plan`（W0–W8 done）  
> 目标：让代码、参数、结果可仲裁；支持 straight-through、stepwise、staged validation；支持本地与 HPC 同一执行契约。

---

## 1. 核心原则

```text
审计对象是 code / params / result
站点和超算只是执行位置
UI 是仲裁和审计工作面
已有仲裁链和审计链直接复用，不新建第二套
```

已有可复用：

```text
CodeSnapshot / CodeDerivation / ToolRelease
TaskGraph / plan_hash
computed evidence / claim / review / report
decision trace / human action
execution site / site job / runner token
HPC Slurm/TES adapter (B3)
```

不新增：

```text
不新建 claim / evidence / arbitration 表
不新建第二套 review 体系
不把站点或 HPC 做成独立审计对象
```

## 2. 执行对象

```text
WorkflowContract
  mode: straight_through | stepwise | staged
  nodes / edges
  node:
    node_id
    code_release_id
    code_digest
    entrypoint
    params_schema
    gate_policy: none | checkpoint | review_after | approve_before
    checkpoint: bool
    inputs / outputs

Run
  code version + plan_hash + site + mode + validation_tier

RunStep
  node + code_digest + params_hash + state + checkpoint

RunBranch
  parent_run_id + base_step_id + base_checkpoint_id
```

## 3. 执行模式

### straight_through

```text
计划批准 -> 运行到结束
不暂停内部节点
仍记录 checkpoint 和 decision trace
```

### stepwise

```text
节点完成 -> checkpoint -> gate
gate 等待 human action
批准后继续
```

### staged

```text
L0/L1 -> L2 分层抽样验证 -> promotion -> L3 全量
```

三者可组合。

## 4. 分层抽样

| 层级 | 数据 | 目标 |
|---|---|---|
| L0 | synthetic / unit | 代码路径、schema、异常 |
| L1 | smoke 小样本 | 加载、执行、artifact、指标结构 |
| L2 | 分层代表样本 | 统计稳定性、与 baseline 对比 |
| L3 | full / production | 正式运行；需要 promotion |

采样要求：

```text
sampling_id
source data asset / dataset hash
site
strata keys
method
seed
n_min / fraction
selected IDs hash
sampler code version
manifest artifact ref
```

规则：

```text
按 condition / batch / site / cell type 等 strata 抽样
稀有 strata 至少保留 n_min
不取前 N 行代替分层抽样
采样发生在数据所在 site
raw 数据不上传中心
```

## 5. Promotion

```text
code_digest + plan_hash + sampling_manifest_hash
  -> validation record
  -> human promotion
  -> allow L3/full run
```

强制：

```text
L3 run 创建前检查匹配的 promotion
缺失/不匹配 -> 拒绝
代码或参数变化 -> 旧 promotion 失效
旧 validation 保留
```

## 6. Scanpy 基线（S0 实测）

```text
scanpy 1.12.6
official PBMC3K
raw: 2700 cells x 32738 genes
file sha256: 89a96f1beaa2dd83a687666d3f19a4513ac27a2a2d12581fcd77afed7ea653a1

min_genes=200, min_cells=3 -> 2700 x 13714
median genes 816, median counts 2196, median mito 2.03%
n_genes<2500, pct_mito<5 -> 2638 cells, removed 62
HVG (0.0125/3/0.5) -> 1838
PCA 50, n_neighbors=10, n_pcs=40
Leiden resolution=1.0, seed=0 -> 9 clusters
markers: T / Myeloid / B / NK / Platelet
```

## 7. 阶段表

| 阶段 | 目标 | 关键任务 | 验收 |
|---|---|---|---|
| S0 | Scanpy 可行性 | 隔离 venv、官方 PBMC3K、QC/PCA/Leiden/marker | done；已实测 |
| S1 | WorkflowContract + 状态基础 | S1.0 contract/hash/param impact；S1.1 bio_run_steps/checkpoint/branch | contract 可验证；gate 未批准不能继续 |
| S2 | Sampling/Promotion | sampling plan/manifest、validation record、promotion gate | 无 promotion 不能创建 L3 |
| S3 | Scanpy local runner | 固定 PBMC3K workflow、step checkpoint、resume | L2 -> L3 local 可重复 |
| S4 | HPC adapter | 复用 B3 Slurm/TES；one node per site job；outbound poll | fake scheduler 上同一 contract 可跑 |
| S5 | UI | Validation Ladder、step timeline、param diff、branch compare、HPC job | 人类可审批/分叉/比较 |
| S6 | E2E 验收 | PBMC3K L0-L3、参数分支、审计链回归 | 所有 gate 可追溯；旧 run 不丢 |

## 8. S1 拆分

### S1.0 WorkflowContract（本轮）

```text
services/runtime/bio_workflow.py
tests/test_bio_workflow.py
```

能力：

```text
contract 校验
contract hash
DAG cycle 检测
params -> affected nodes
gate policy 校验
```

### S1.1 状态模型（下一轮）

```text
bio_run_steps
checkpoint_ref
base_step_id / base_checkpoint_id
运行分支
step approve / continue API
```

## 9. 不做什么

```text
不新增 claim/evidence 仲裁链
不自动接受 claim
不自动批准 ToolRelease
不允许任意 shell / 任意 Python 代码
不把 raw 数据上传中心
不把 B4 仪器电脑当作已接真实设备
```

## 10. 验收原则

```text
代码不可原地修改
参数不可原地修改
旧 run / validation 保留
full run 需要匹配 promotion
step gate 未批准不能继续
HPC 与本地使用同一 contract
```


---

## 11. S1.0 完成（2026-12-15）

```text
services/runtime/bio_workflow.py
tests/test_bio_workflow.py
```

能力：

```text
WorkflowContract 校验
mode / gate_policy / checkpoint 校验
contract_hash
DAG cycle 检测
params -> affected nodes
上游参数修改回退到对应节点及下游
```

测试：

```text
S1.0: 5 tests OK
```

S1 仍为 in progress；S1.1 需要：

```text
bio_run_steps
checkpoint_ref
base_step_id / base_checkpoint_id
step approve / continue API
```


---

## 12. S1.1 完成（2026-12-15）

```text
deploy/sql/120_bio_run_steps.sql
services/runtime/bio_steps.py
routes/bio.py
tests/test_bio_steps_routes.py
```

能力：

```text
bio_run_steps
bio_run_checkpoints
experiment_runs.execution_mode / workflow_contract_hash
experiment_runs.base_step_id / base_checkpoint_id
step initialize / list / approve
checkpoint list
branch create（复用 create_bio_run 准入，parent_run_id + run_version）
```

API：

```text
GET  /api/bio/runs/<run_id>/steps
POST /api/bio/runs/<run_id>/steps
POST /api/bio/runs/<run_id>/steps/<step_id>/approve
GET  /api/bio/runs/<run_id>/checkpoints
POST /api/bio/runs/<run_id>/branches
```

验证：

```text
S1.1 route tests: 7 tests OK
S1.0 contract: 5 tests OK
migration lock: 120_bio_run_steps
validate_arch: json_routes=430 app_routes=430
```

S1 状态：done；S2 sampling / validation / promotion 未开始。

边界：

```text
step approve 需要 human action
branch 需要 human action
未批准 gate 不能继续
branch 复用 create_bio_run 的 run 准入
```


---

## 13. S2 完成（2026-12-15）

```text
deploy/sql/121_bio_sampling_validation.sql
services/runtime/bio_sampling.py
services/runtime/bio_validation.py
services/experiments/bio_runs.py
routes/bio.py
tests/test_bio_sampling_validation_routes.py
```

能力：

```text
sampling plan / manifest
validation record
validation human approve（复用 review / decision trace）
L3 run 准入检查 approved L2 promotion、code_digest、plan_hash
```

API：

```text
POST /api/bio/cases/<case_id>/sampling-plans
GET  /api/bio/cases/<case_id>/sampling-plans
POST /api/bio/cases/<case_id>/sampling-manifests
GET  /api/bio/cases/<case_id>/sampling-manifests
POST /api/bio/runs/<run_id>/validation-records
GET  /api/bio/cases/<case_id>/validation-records
POST /api/bio/validations/<validation_id>/approve
```

验证：

```text
S2 route tests: 7 tests OK
bio steps / run / cases / insert / migration: 28 tests OK
validate_arch: json_routes=437 app_routes=437
migration lock: 121_bio_sampling_validation
```

S2 状态：done；S3 Scanpy local runner 未开始。


---

## 14. S3.0 完成（2026-12-15）

```text
scripts/scanpy_pbmc3k_step.py
services/runtime/scanpy_workflow.py
services/runtime/scanpy_runner.py
tests/test_scanpy_runner.py
```

能力：

```text
固定 PBMC3K WorkflowContract
load / qc / filter / normalize / hvg / pca / neighbors / cluster / markers
每步写入 h5ad checkpoint + metrics.json
local runner 支持 review_after / approve_before gate
file checkpoint result 可重复
```

真实执行：

```text
PBMC3K 步进执行成功
checkpoint 9 个步骤
cluster: 9 clusters
markers: T / Myeloid / B / NK / Platelet
```

测试：

```text
scanpy runner tests: 2 tests OK
实际 PBMC3K step runner: 通过
```

S3 仍为 in progress；S3.1 需要：

```text
把 ScanpyLocalRunner 接到 bio_run_steps
step start / checkpoint / gate approve 后继续
local run CLI / coordinator
```


---

## 15. S3.1 完成（2026-12-15）

```text
services/runtime/scanpy_runner.py
scripts/run_scanpy_local.py
tests/test_scanpy_runner.py
services/experiments/tool_registry.py（修复 INSERT placeholder）
```

能力：

```text
ScanpyRunCoordinator 连接 bio_run_steps
step start -> Scanpy 执行 -> checkpoint -> gate
review_after 停下等待 approve
approve 后从 checkpoint 继续
approve_before 未批准拒绝执行
```

真实 DB 联调：

```text
run_id: bio_cd632d2e4b3a4997
history:
  awaiting_approval: step_qc
  awaiting_approval: step_cluster
  awaiting_approval: step_markers
  completed
9 steps completed
3 gates approved
checkpoint 写入 bio_run_checkpoints
```

测试：

```text
scanpy runner/coordinator tests: 4 tests OK
实际本地 DB + Scanpy 联调：通过
```

S3.1 状态：done；S3.2 需要实际 L1/L2 sampling 与 promotion E2E。


---

## 16. S3.2 完成（2026-12-15）

```text
scripts/scanpy_pbmc3k_sample.py
services/runtime/bio_cases.py（修复 dict row 版本查询）
```

抽样：

```text
L1: 300 cells, random, seed=0
L2: 676 cells, stratified by n_genes_by_counts QC quartiles
     strata 0/1/2/3 each 169
     selected_ids_hash 2dbb...
L2: validation approved
L3: full PBMC3K 2700 cells, admission passed
```

真实 E2E：

```text
case_id: case_scanpy_validation_demo
task_graph_id: tg_4b50e4fcca6648e9
L1 run: bio_a2e11fceb2ac4343
L2 run: bio_d6e7269ef2014b9d
validation: val_796e406540854c3f (approved)
L3 run: bio_36b46a304829427d
```

每一步：

```text
L1/L2/L3 均完成 9 steps
qc / cluster / markers 三个 gate 人工批准
L3 创建前通过 approved L2 promotion
```

S3.2 状态：done；S4 HPC adapter 未开始。


---

## 17. S4.0 完成（2026-12-15）

```text
services/runtime/scanpy_hpc_runner.py
tests/test_scanpy_hpc_runner.py
```

能力：

```text
ScanpyHpcStepRunner
一个 Scanpy node -> 一个 HpcScheduler job
复用 SlurmScheduler / TesScheduler 接口
run.sh + job dir + output h5ad + metrics
poll status / timeout / cancel
```

测试：

```text
S4.0 fake scheduler tests: 2 tests OK
未连接真实 Slurm/TES 集群
```

S4 仍为 in progress；S4.1 需要：

```text
site job / signed bundle 桥接
把 HPC step runner 接到 outbound SiteRunnerClient
真实集群配置 / quota / bind mounts
```

