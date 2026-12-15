# 生信 Agent 执行站点、设备数据与代码二次开发计划表（v0.10）

> 日期：2026-12-15  
> 状态：completed；B0–B9 done；B4 pre-research remains open  
> 版本：v0.10（B9 验收完成）  
> 范围：Bio Agent 的执行拓扑、仪器数据接入、代码工作区与生产工具沉淀  
> 前置：P0/P1、B2–B3、E3–E8 已完成；B4 为预研；C-001 继续冻结  
> 机器可读：`00-execution-plan.json`

---

## 0. 为什么需要这份计划

### R1. 生信分析多种多样，必须因地制宜调度

不同分析对 CPU、GPU、内存、磁盘、网络、参考数据、容器和调度器要求不同；
数据可能位于本机、服务器、HPC、超算或产生数据的设备计算机。不能假设所有任务都在
SciPal 所在主机执行。

### R2. 实验室设备数据必须能被系统接入或调用

流式细胞仪等设备的计算机可能保存 FCS/CSV/TSV 文件或仪器本地数据库。系统需要：

```text
在本机数据旁执行
或调用仪器侧 SiteRunner
只读访问本地数据
不强制上传原始数据
```

### R3. 科研过程需要二次开发，DSH 的代码能力必须可复用

科研中经常需要：

```text
画图
改 QC 规则
改特征工程
拆开 Python/R 包
修改算法
加 wrapper
试验新版本
```

因此不能只允许“调用已注册工具”。应允许 DSH 在隔离工作区修改代码，但生产工具必须
经过测试、构建、签名和发布。DSH 是代码/规划能力，不是生信运行时的宿主。

---

## 0.1 外部参考：iGeneT Pro 与 GeneT Agent

2026-12-15 调查的公开资料显示：

| 项目 | 公开定位 | 可借鉴点 |
|---|---|---|
| iGeneT Pro | 专业级基因检测智能解读平台/工作站；从变异解析到报告，支持多类变异并集成文献证据/评级库 | 工作站/边缘部署、端到端链路、报告作为输出、证据和评级库 |
| GeneT Agent | 基因检测通用智能体；自动识别需求、任务拆解、临床问诊、生信分析、质控、证据查询、报告、咨询 | case 级任务编排、任务图、工具/数据库检索、可追溯步骤、受控反馈 |

它们背后的 BGI 智惠医学系统公开强调：

```text
数据聚生态
智能惠场景
云边智协同
数据底座 -> 数据治理 -> 数据资产 -> 应用平台 -> 专业服务
```

对计划的影响：

```text
1. 增加 BioCase，承载一个案例的 context / task graph / runs / evidence / report
2. 把 BioPlan 升级为 TaskGraph，而不是线性 steps
3. 把 Workstation / Edge 作为正式 ExecutionSite 类型
4. DataAsset 增加治理字段，不只是 path/hash
5. 把 Report 作为一等 artifact
6. 增加 Agent decision trace
7. 把“自我优化”限定为受控 feedback -> 新参数版本/新 task graph -> 人工/仲裁

参考来源：
- https://www.bgi.com/news/2025103004
- https://www.bgi.com/news/2025092501
- https://www.bgi.com/news/2025090901
- https://www.bgi.com/news/2025102204

注意：公开资料主要是产品/新闻口径，没有公开 iGeneT Pro/GeneT Agent 的内部框架、代码或详细调度实现；
厂商给出的 98.5%、60.7% 等数字不可当作独立评测结论。

## 0.2 DSH-Science 与 DCS-Harness 调查

另外两个项目已确认：

| 项目 | 公开仓库 / 包 | 公开定位 | 可借鉴 |
|---|---|---|---|
| DSH-Science | `biociao/dsh-science` / `dsh-science` 0.2.1 | DSH 原生科研工作台：研究循环、工件溯源、Remote SSH、NGS run card、路线图、Quarto 报告、Biomni 模式 | 计划冻结与校验、代码优先执行、工件 provenance、远程执行观测、任务图和评审门禁 |
| DCS-Harness | `BGIResearch/DCS-Harness` / `dsh-dcs-cloud` 2.17.3 | DSH 到 DCS Cloud/Genpilot 的编排适配：项目、模块、运行版本、在线容器/离线任务、审计、报告 | DSH 只做规划/指导，计算交给执行平台；项目/模块/run 版本；先规划后执行；OAA/自评；看门狗断点续跑 |

公开实现模式：

### DSH-Science

```text
research_*  假说 -> 实验 -> 观察 -> 结论 -> 下一问题
ngs_plan    冻结不可变计划 + sha256
ngs_run     重新校验 checksum，审批后按精确 argv 执行
ngs_observe 把日志解析成 ExecutionObservation
artifact_*  版本化 + 每文件 sha256 + command/inputs/env 溯源
remote_*    SSH 到工作站 / SLURM，项目级主机 allowlist
roadmap_*   TaskGraph + 类型边 + 确定性质量校验
reviewer    独立模型评审，可设 gate
Biomni      检索增强规划 + 代码优先 + 反思
```

可借鉴：

```text
1. 计划必须先冻结（plan hash），执行只读冻结计划
2. 代码优先执行要留下 command/input/env/image/artifact 溯源
3. 长时间执行要有 execution observation 和看门狗/断点续跑
4. TaskGraph 要有确定性校验，而不是只保存自然语言步骤
5. 代码编辑可以有 sandbox/审批，但不能绕过执行准备
```

不应照搬：

```text
DSH 不是生产证据/多租户控制面的唯一状态源
本地 .dsh / 项目文件不能代替 SciPal 的 run/evidence/audit DB
SSH host allowlist 不等同于 outbound-only SiteRunner
DSH 原生插件宿主执行不等于跨站/仪器数据隔离
```

### DCS-Harness

```text
DSH = 使用科学家/导师
DCS Genpilot / 在线容器 / 离线任务 = 实际执行
ds_project -> module -> run v1/v2...（历史保留）
dcs_plan_update: drafting -> awaiting_review -> approved
dcs_audit_script: 执行前静态审计
dcs_offline_run / dcs_parallel_run / dcs_workflow_run
dcs_self_review: pass / revise / rerun + OAA
watchdog: 60s 巡检、断点续跑
```

可借鉴：

```text
1. 明确 DSH 是规划/指导层，不是重计算执行层
2. 先规划、用户批准，再执行
3. 项目/模块/run 版本化，重跑产生新版本而不是覆盖
4. 在线容器与离线任务分层
5. 执行前脚本审计；执行后 OAA/自评；看门狗断点续跑
6. 数据/流程/技能的检索与复用入口
```

不应照搬：

```text
dcs_cli 任意命令逃生舱不能成为生产入口
本地 JSON 项目状态不能代替 SciPal 持久化控制面
DCS Cloud 强耦合，不能直接搬到本机/仪器/其他 HPC
审批后全自动、无逐节点人工 gate 的设计不适合高风险生信
自评结果必须当 evidence candidate，不能直接当权威结论
```

### 结论：我们借用哪条路线

```text
借鉴 DCS-Harness 的分层：
  DSH 规划/代码/解释
  SciPal 控制面
  SiteRunner 执行
借鉴 DSH-Science 的质量机制：
  plan freeze + checksum
  execution observation
  artifact provenance
  TaskGraph validation
  independent review / gate
```

### 建议新增的 DSH 适配契约

```text
DSHAdapter
  只调用 SciPal API/MCP
  不直连站点 SSH
  不持有生产数据 DSN
  不把 .dsh 文件当权威状态
  输出结构化 BioPlan / TaskGraph / BioResult

PlanHash
  BioCase 的 TaskGraph 冻结 hash
  run 必须引用冻结 hash

ExecutionObservation
  counts / progress / task attempt / stage
  来源 SiteRunner

ReviewRecord
  independent review + OAA
  只能作为证据/仲裁输入，不能绕过 human gate

RunVersion
  重跑产生 v2/v3，历史不可变
```

### 许可证

两项目公开仓库均为 MIT；代码可复用但需保留版权/许可声明，架构/产品概念可借鉴。
仍不能从公开 README 推断其内部生产架构；以上是实现模式层面的调查，不是代码审计结论。

参考：
- https://github.com/biociao/dsh-science
- https://github.com/BGIResearch/DCS-Harness
- https://www.dshplugin.store/plugin/biociao/dsh-science
- https://www.npmjs.com/package/dsh-dcs-cloud

### 另外两个项目

已确认的另外两个项目是 `DSH-Science` 与 `DCS-Harness`，已在上节补充；其中 `dsh-science` 是 DSH 原生工作台，`dsh-dcs-cloud` 是 DSH 到 DCS 的执行适配层。

---

## 1. 总体结构

```text
Bio Agent / DSH
  规划、解释、代码编辑、提出候选工具
        |
        v
SciPal Bio Control Plane
  run、tool release、site scheduling、evidence、arbitration、audit
        |
        v
SiteRunner
  local / server / HPC / instrument computer
```

三条原则：

```text
1. 数据在哪，优先在哪里计算
2. DSH 不直接充当生产 runner
3. 生产证据只接受已发布的 ToolRelease
```

---

## 2. 关键对象

| 对象 | 作用 | 归属 |
|---|---|---|
| `ExecutionSite` | 一个可执行位置及其能力、策略、健康状态；含 workstation/edge/instrument | SciPal |
| `BioCase` | 一个案例的临床/实验上下文、任务图、runs、证据、报告 | SciPal |
| `DataAsset` | 绑定 site 的数据集/路径/hash/data_class/治理/谱系 | SciPal |
| `SiteRunner` | 安装在数据所在地的受信任执行组件 | site 管理员 |
| `CodeSnapshot` | 上游代码/包/commit/license | Code 索引 |
| `CodeWorkspace` | DSH 可编辑的隔离工作区 | DSH / Code 索引 |
| `CodeDerivation` | 对某个 CodeSnapshot 的 patch/测试/构建 | Code 索引 |
| `ToolRelease` | 可执行、不可变、带 image digest 与 provenance 的生产工具版本 | Tool registry |
| `TaskGraph` | case 内的任务节点、依赖、分支、人工 gate | SciPal |
| `Report` | 由 case/runs/evidence/artifact 生成的可审计报告 | SciPal |
| `AgentDecisionTrace` | 计划/参数/工具/重规划决策的轨迹 | SciPal |
| `DSHAdapter` | DSH 到 SciPal 的薄适配层，不拥有权威状态 | DSH integration |
| `ExecutionObservation` | 站点执行观测：阶段、counts、task attempt | SiteRunner |
| `ReviewRecord` | 独立评审/OAA，作为证据或仲裁输入 | SciPal |
| `Run` | 一次执行，绑定 dataset、site、tool release、参数 | SciPal |
| `Artifact` | 运行输出/QC/图/日志，带 sha256 和来源 | Artifact store |

---

## 3. 阶段计划表

| 阶段 | 目标 | 关键任务 | 产出 | 验收 |
|---|---|---|---|---|
| B0 | 建立契约与边界 | 定义 Site/Data/CodeDerivation/ToolRelease/Run/BioCase/TaskGraph/Report/DecisionTrace 字段；定义 DSHAdapter 边界与 plan-hash/run-version/observation/review 契约；确认 DSH 与 SciPal 权责 | 核心契约草案 + 1 份 ADR | 文档评审通过；不写业务代码 |
| B1 | ExecutionSite + DataAsset + locality | site 注册、能力广告、数据绑定、数据分级；调度优先匹配 dataset site；无匹配时 `site_unavailable` | migration + service + API/CLI + scheduler contract | 本机 + 1 个服务器 site 可见；无权限 site 被拒绝；不在错误 site 自动复制 raw 数据 |
| B2 | SiteRunner 基础 | Workstation / local / server runner；outbound-only；bundle 签名；只读挂载；scratch | runner CLI + submit/status/collect | 一个固定 ToolRelease 在 workstation/server site 完成 QC |
| B3 | HPC 站点 | Slurm/TES adapter；job id/租约/日志/artifact 回传 | HPC runner adapter + tests | Slurm/TES 任务可提交、取消、回传 manifest |
| B4 | 仪器电脑（pre-research） | 无仪器电脑/真实数据；研究 SiteRunner 安装、只读目录、FCS/CSV/TSV、网络/权限、样本数据与上传策略 | 预研记录 + 可行性结论 + 门禁决策 | 满足硬件/数据/安全条件后才进入实现；不写 instrument runner |
| B5 | 代码库接入与搜索 | GitHub/Zenodo/zip/package → CodeSnapshot；code_rag 索引；license/SBOM | code ingest CLI + search test | 搜到代码能追溯 repo/commit/license |
| B6 | DSH CodeWorkspace | DSH 读取代码、解包、改算法、写 patch、跑单测、跑小数据、生成 Derivations；DSHAdapter 只调用 SciPal API，不直连站点/生产 DSN | workspace API + sandbox test + adapter | DSH 修改代码有 diff、测试和快照；不自动生产 |
| B7 | ToolRelease 发布 | image digest + params/QC contract + test/SBOM/license + human approve | release pipeline + registry extension | 生产 run 只能引用已批准 ToolRelease |
| B8 | Case / Run / Evidence 串联 | BioCase + TaskGraph；run 绑定 plan-hash/site/dataset/code/derivation/release/artifact；RunVersion；ExecutionObservation；Report；ReviewRecord；AgentDecisionTrace；computed evidence；受控 feedback | migration + case/run API + report + evidence path | case 可从头追溯；QC metric → computed evidence → human/arbitration；报告可审计 |
| B9 | 评估与验收 | site 调度、仪器数据、代码派生、case 级编排、报告、DSH 适配、可复现性回归 | harness bio assertions + benchmark | 失败可定位；无跨 site raw 数据泄漏；case/run/evidence/report 一致 |

---

## 4. 三个重点设计

### 4.1 站点调度

```text
DataAsset.site_id -> 优先候选 site
Run.site_policy = require | prefer | allow
```

调度检查：

```text
tool release 是否可用
image digest 是否可拉取/已存在
resource profile 是否满足
data class 与 site egress policy 是否允许
runner kind / scheduler 是否匹配
```

失败必须显式返回：

```text
site_unavailable
policy_denied
data_locality_denied
image_unavailable
resource_insufficient
```

不得静默把 raw 数据复制到云端或另一台机器。

### 4.2 仪器数据

```text
仪器电脑
  -> SiteRunner（outbound-only）
  -> 只读数据目录
  -> 本地 scratch
  -> manifest / QC / artifact 回传
```

允许的接入方式：

```text
共享目录/Watch folder
仪器电脑本地 SiteRunner
带签名清单的离线介质导入
（可选）仪器厂商本地 API / SQLite 导出
```

不接受：

```text
DSH 直接 SSH 仪器
Agent 直接读取原始 FCS 全文
任意 shell
把仪器数据默认上传云端
```

流式数据至少需要：

```text
FCS 文件 hash
样本/panel/通道 metadata
gating/QC 参数
输出图/表 artifact
原始数据留存 site
```

### 4.3 代码二次开发

```text
CodeSource / CodeSnapshot
  -> CodeWorkspace（DSH）
  -> CodeDerivation（patch + tests + build）
  -> ToolCandidate
  -> 人工审批
  -> ToolRelease
```

DSH 可以：

```text
搜索、阅读、解包、修改算法、加 wrapper、改依赖、跑测试
```

DSH 不可以：

```text
直接改生产 image
直接让修改后的代码进入正式证据
绕过 license/SBOM/测试
持有生产数据 DSN
```

生产 run 记录：

```text
tool_release_id
source_snapshot_id
code_derivation_id
image_digest
parameter_version
site_id
```

---

## 5. 当前可复用的底座

```text
experiment_runs + durable run worker
ToolRegistry / ToolSpec / container_image
artifact manifest / object store
computed EvidenceRef / arbitration
code_rag 代码搜索
harness bio assertions
job root / Nextflow adapter
tenant quota/lifecycle
```

需要新增的主要对象：

```text
ExecutionSite
DataAsset
SiteRunner
CodeSnapshot / CodeWorkspace / CodeDerivation
ToolRelease（在 ToolSpec 上扩展 provenance）
```

---

## 6. 先确认的决策

```text
1. 第一类 site：本机、服务器、HPC、仪器电脑，先做哪一个？
2. 第一类设备数据：流式 FCS 是否作为第一个 DataAsset 类型？
3. DSH 代码修改边界：允许拆包改算法，但生产必须经过 ToolRelease 审批？
4. 第一类 assay：bulk RNA-seq、scRNA-seq 或流式？
5. 允许离线数据导入，还是要求 site 始终 outbound-only？
6. 另外两个待调研项目的名称/链接是什么？
```

推荐 v0.1：

```text
先做：本机 + 一个服务器 site
再接：仪器电脑 SiteRunner（流式 FCS）
代码：DSH 可以改，但只进 Derivation
生产：只接受 ToolRelease
数据：raw 默认不出站
```

---

## 7. 不在本计划 v0.1

```text
C-001 CodeRAG 零跨库
云主机自动拉起
任意 shell 执行
无审批自动修改生产工具
跨站点自动搬运 raw 数据
临床自动结论
```

---

## 8. B0 产出（2026-12-15）

```text
docs/adr/ADR-007-bio-execution-topology.md
docs/contracts/bio-execution-site-contract.md
docs/contracts/bio-case-taskgraph-code-contract.md
docs/contracts/bio-dsh-adapter-contract.md
```

B0 只定义契约和边界，不写运行时业务代码。等待评审后再进入 B1。

---

## 9. B1 产出（2026-12-15）

```text
deploy/sql/114_bio_execution_sites.sql
services/runtime/execution_sites.py
routes/bio.py
tests/test_execution_sites.py
tests/test_bio_routes.py
```

已实现：

```text
ExecutionSite registry
DataAsset registry
require / prefer / allow locality
data_class / tool allowlist / runner_kind / status admission
workspace isolation
stable denial codes
```

B1 状态：done；B2 未开始。

---

## 10. B2 完成（2026-12-15）

```text
B2a security kernel
  Ed25519 signed bundle
  site/workspace/plan_hash validation
  read-only data_mounts
  tool/data_class allowlist
  scratch audit
  BioRunnerPort delegation
  CLI verify/submit/status/collect/cancel

B2b queue/outbound
  site_jobs + site_runner_tokens
  lease claim
  runner token
  outbound claim client
  complete callback
  fixed QC fixture E2E
```

仍未做（后续阶段）：

```text
真实生产 ToolRelease 的 Nextflow QC E2E
multi-node / HPC 队列
production artifact upload / evidence binding
```

B2 状态：done（固定 QC fixture E2E）；B3 未开始。

---

## 11. B3 完成（2026-12-15）

```text
services/runtime/hpc_runner.py
tests/test_hpc_runner.py
```

实现：

```text
HpcBioRunner
SlurmScheduler (sbatch / squeue / sacct / scancel)
TesScheduler (HTTP /tasks)
job dir + Nextflow command + result.json/artifacts
idempotent submit, status, collect, cancel
```

说明：

```text
Slurm/TES 的 command/HTTP transport 可注入，单元测试覆盖适配逻辑
未在真实超算/TES 服务上运行
site job lease 仍由 B2b 中心队列提供
```

B3 状态：done；B4 为 pre-research。

---

## 12. B4 预研（pre-research）

当前没有仪器电脑和真实仪器数据，因此 B4 从“待实施”改为“预研”：

```text
B4 implementation: not started
B4 pre-research: active
blocked_by: instrument computer + real data
```

详见：`docs/plans/bio-agent/B4-instrument-preresearch.md`

预研目标：

```text
SiteRunner 安装可行性
只读共享目录 / watch folder / 离线介质 / 厂商 API
FCS / CSV / TSV 元数据与样本格式
网络、权限、账号、磁盘与数据留存策略
raw 数据不出站、artifact 回传边界
```

进入 B4 实现前必须有：

```text
可用的仪器电脑
一份可授权使用的真实样本导出数据
明确的 SiteRunner 安装与只读访问路径
安全/权限评审通过
```

B4 预研期间不写 instrument runner，不接真实仪器，不把 B4 标成 done。
B5 是当前下一个实施阶段。

---

## 13. B5 完成（2026-12-15）

```text
code_rag/source_ingest.py
code_rag/source_meta.py
code_rag/ingest.py
code_rag/api.py
code_rag/schema.sql
scripts/ingest_code_source.py
tests/test_code_source_ingest.py
```

能力：

```text
GitHub / Zenodo / zip / package 源物化为本地 snapshot
license 检测
CycloneDX-shaped SBOM（依赖 manifest）
source_type / archive_sha256 / sbom_json
搜索 hit 返回 repo / commit / license / source_type / sbom
code_rag ingest 新增 --commit / --source-type / --archive-sha256
```

说明：

```text
SBOM 是 manifest 级别，不是完整依赖解析
GitHub/Zenodo/package 的网络/外部服务路径未在单元测试中真实联网
zip 物化、路径穿越、license/SBOM、搜索 provenance 已测试
```

B5 状态：done；B6 未开始。

---

## 14. B6 完成（2026-12-15）

```text
deploy/sql/116_bio_code_workspaces.sql
services/runtime/code_workspaces.py
routes/bio.py
tests/test_code_workspaces.py
tests/test_bio_code_workspaces_routes.py
```

实现：

```text
CodeWorkspace 根目录由 SciPal 分配
CodeDerivation 记录 patch / patch_hash / tests / test_status / SBOM
derivation 初始状态 candidate
不创建 ToolRelease（B7）
DSH 通过 HTTP API 调用，不直连 DB/站点
```

API：

```text
POST/GET /api/bio/code-workspaces
GET      /api/bio/code-workspaces/<code_workspace_id>
POST     /api/bio/code-workspaces/<code_workspace_id>/derivations
GET      /api/bio/code-derivations/<derivation_id>
```

B6 状态：done；B7 未开始。

---

## 15. B7 完成（2026-12-15）

```text
deploy/sql/117_bio_tool_releases.sql
services/runtime/tool_releases.py
services/experiments/tool_registry.py
services/experiments/bio_runs.py
routes/bio.py
tests/test_tool_releases.py
tests/test_bio_tool_release_routes.py
```

能力：

```text
CodeDerivation -> ToolRelease draft
tests must pass
license + SBOM required
source_snapshot_id / derivation_id / image_digest
human action approval -> active / approved
run admission rejects draft / rejected / retired
legacy tools remain compatible
```

API：

```text
POST /api/bio/tool-releases
POST /api/bio/tool-releases/<tool_id>/<version>/approve
GET  /api/bio/tool-releases/<tool_id>/<version>
```

说明：

```text
legacy 直连工具保留兼容
新 provenance release 必须 approved 才能进入 run admission
```

B7 状态：done；B8 未开始。

---

## 16. B8 进行中（2026-12-15）

已完成骨架：

```text
deploy/sql/118_bio_case_graph.sql
services/runtime/bio_cases.py
routes/bio.py
services/experiments/bio_runs.py
tests/test_bio_cases.py
tests/test_bio_case_routes.py
```

```text
BioCase
TaskGraph + plan_hash
TaskGraph approve（human action）
Report / Review / Observation / DecisionTrace
experiment_runs: case_id / task_graph_id / plan_hash / run_version / site_id /
                data_asset_ids / code_derivation_id / tool_release_id
run creation 绑定 approved task graph 与 plan_hash
```

仍未完成：

```text
QC metric -> computed EvidenceRef -> claim/arbitration 的自动证据桥
完整 execution observation 回填
Report 与 claim/evidence 的最终仲裁串联
```

B8 状态：in_progress；不标 done。

---

## 17. B8b 完成（2026-12-15）

```text
services/runtime/bio_evidence.py
routes/bio.py
tests/test_bio_evidence.py
```

能力：

```text
run.metrics_json / artifact_refs
  -> computed EvidenceRef candidate
  -> 现有 claims.pg_write.add_computed_evidence()
  -> 现有 formal gate / arbitration
```

规则：

```text
不新建 evidence 表
要求已有 claim_id，不自动创建/接受 claim
metric 必须存在，artifact_id 必须存在
relation 仅 supports / opposes / neutral
```

API：

```text
POST /api/bio/runs/<run_id>/computed-evidence
```

说明：

```text
ExecutionObservation 通过 B8a API 写入；SiteRunner 自动回填仍可在后续接入
computed evidence 进入现有 claim 后，由现有 formal gate / arbitration 判断
```

B8 状态：done（manual observation API + computed evidence bridge）；B9 未开始。

---

## 18. B9 完成（2026-12-15）

```text
services/harness/bio_acceptance.py
scripts/bio_acceptance.py
tests/test_bio_b9_acceptance.py
```

验收覆盖：

```text
site locality（raw 不跨 site）
no raw cross-site scheduling
TaskGraph plan_hash 稳定性/变更
CodeWorkspace candidate derivation
ToolRelease draft -> human approve -> runnable
computed evidence from run metrics
harness metric_range / artifact_sha256 / artifact_role / evidence_source
B4 pre-research gate
```

结果：

```text
scenario checks: all pass
key test modules: 59 tests OK
B4: pre_research（无仪器电脑/真实数据）
```

B9 状态：done；B4 仍为 pre-research，不属于 B9 实现验收范围。
