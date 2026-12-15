# 生信 Agent 执行站点、设备数据与代码二次开发计划表（v0.2）

> 日期：2026-12-15  
> 状态：planned，尚未授权实施  
> 版本：v0.2（加入 iGeneT Pro / GeneT Agent 调查启示）  
> 范围：Bio Agent 的执行拓扑、仪器数据接入、代码工作区与生产工具沉淀  
> 前置：P0/P1、B2–B4、E3–E8 已完成；C-001 继续冻结  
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

### 待确认的两个项目

用户另有两个项目需要纳入参考，但目前尚未给出名称/链接；待确认后补充到本节和 JSON 的
`additional_reference_projects`。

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
| `Run` | 一次执行，绑定 dataset、site、tool release、参数 | SciPal |
| `Artifact` | 运行输出/QC/图/日志，带 sha256 和来源 | Artifact store |

---

## 3. 阶段计划表

| 阶段 | 目标 | 关键任务 | 产出 | 验收 |
|---|---|---|---|---|
| B0 | 建立契约与边界 | 定义 Site/Data/CodeDerivation/ToolRelease/Run/BioCase/TaskGraph/Report/DecisionTrace 字段；确认 DSH 与 SciPal 权责 | 核心契约草案 + 1 份 ADR | 文档评审通过；不写业务代码 |
| B1 | ExecutionSite + DataAsset + locality | site 注册、能力广告、数据绑定、数据分级；调度优先匹配 dataset site；无匹配时 `site_unavailable` | migration + service + API/CLI + scheduler contract | 本机 + 1 个服务器 site 可见；无权限 site 被拒绝；不在错误 site 自动复制 raw 数据 |
| B2 | SiteRunner 基础 | Workstation / local / server runner；outbound-only；bundle 签名；只读挂载；scratch | runner CLI + submit/status/collect | 一个固定 ToolRelease 在 workstation/server site 完成 QC |
| B3 | HPC 站点 | Slurm/TES adapter；job id/租约/日志/artifact 回传 | HPC runner adapter + tests | Slurm/TES 任务可提交、取消、回传 manifest |
| B4 | 仪器电脑 | 流式细胞仪等设备 SiteRunner；FCS/CSV/TSV 数据接入；只回传结果 | instrument runner + FCS DataAsset 示例 | 客户机数据不出站；QC/图可回传（除非政策允许） |
| B5 | 代码库接入与搜索 | GitHub/Zenodo/zip/package → CodeSnapshot；code_rag 索引；license/SBOM | code ingest CLI + search test | 搜到代码能追溯 repo/commit/license |
| B6 | DSH CodeWorkspace | DSH 读取代码、解包、改算法、写 patch、跑单测、跑小数据、生成 Derivations | workspace API + sandbox test | DSH 修改代码有 diff、测试和快照；不自动生产 |
| B7 | ToolRelease 发布 | image digest + params/QC contract + test/SBOM/license + human approve | release pipeline + registry extension | 生产 run 只能引用已批准 ToolRelease |
| B8 | Case / Run / Evidence 串联 | BioCase + TaskGraph；run 绑定 site/dataset/code/derivation/release/artifact；Report；AgentDecisionTrace；computed evidence；受控 feedback | migration + case/run API + report + evidence path | case 可从头追溯；QC metric → computed evidence → human/arbitration；报告可审计 |
| B9 | 评估与验收 | site 调度、仪器数据、代码派生、case 级编排、报告、可复现性回归 | harness bio assertions + benchmark | 失败可定位；无跨 site raw 数据泄漏；case/run/evidence/report 一致 |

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
