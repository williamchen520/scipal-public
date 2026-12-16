# 研究执行基础设施与平台自审计——详细设计方案

> 日期：2026-12-15  
> 状态：design_only / 未实现 / 未接入真实实验室、HPC 或医疗机构生产环境  
> 文档编号：06  
> 定位：研究执行基础设施（实验室、研究员电脑、平台服务器、HPC/超算）的接入设计与平台自身可审计性。  
> 依赖：入职后与医院、重通院、实验室、信息中心、HPC 运维、平台运维、伦理/法务和外部审计共同确认；当前阶段只做设计。

---

## 0. 一句话

```text
06 不是再做一个 Agent，而是回答：
经审计的代码、方案和任务，怎样安全地进入实验室、电脑、服务器和超算；
以及维持整个平台的代码、配置、权限、迁移、备份、回滚和人员操作，
本身怎样被独立审计。
```

三条边界：

```text
04：数据怎么被授权、访问、计算、披露
05：研究方案怎么被审阅、修订、共识、拆解和执行
06：执行设施怎么接、网络怎么通、资源怎么管、平台自身怎么被审计
```

05 的“执行”必须有 06 的“基础设施”承载；06 不决定研究方案和数据是否被允许，只负责在授权范围内安全执行和留下审计证据。

---

## 1. 目标与不做什么

### 1.1 目标

```text
1. 把执行位置抽象成可登记的 ExecutionSite
2. 通过 signed SiteJob 把已批准的任务送达到数据/设备/集群端
3. 数据默认留在持有方，只读挂载，结果受控回传
4. 不要求医院或实验室开放公网入站
5. 支持人工、outbound site runner、LIMS/ELN/仪器接口三种接入深度
6. 支持本地电脑、服务器、HPC/超算、实验室工作站
7. 记录作业、资源、配额、镜像、代码、参数、checkpoint、日志和结果
8. 平台自身的部署、配置、权限、迁移、备份、恢复、回滚也可审计
9. 任何失败可分类、可重试、可隔离、可人工处置
```

### 1.2 不做什么

```text
不建设医院数据仓库
不默认集中原始临床数据
不要求医院开放入站端口
不让 Agent 任意 ssh / shell / 挂载
不由平台决定研究方案、伦理或临床解释
不由平台自动审批 HPC 资源越权
不把真实 HPC / 真实仪器 / 真实 LIMS / 真实 ELN 说成已验证
不声称平台自审计已经等同于外部独立审计
```

---

## 2. 执行位置与信任边界

### 2.1 五类执行位置

```text
1. 研究员电脑 / 本地工作站
   交互、检索、提交、查看证据、轻量分析
   不直接写生产审计表，不默认持有生产数据

2. 平台服务器
   API、Web UI、身份、权限、任务控制、证据、审计、报告、readiness

3. 实验室 / 仪器电脑 / LIMS / ELN
   湿实验操作、样本链、试剂、设备、原始数据、操作者记录
   B4 仪器端仍是 pre-research

4. 医院 / 数据持有方 site
   原始临床数据、样本库、影像、组学、EDC
   数据端执行，只读挂载，受控输出

5. HPC / 超算 / 集群
   调度器、队列、quota、bind mount、作业状态、checkpoint、结果回收
   真实 HPC 尚未验证
```

### 2.2 信任区

```text
Human / Workbench
  -> Platform Control Plane
      -> Signed SiteJob
          -> Execution Site (workstation / lab / hospital / HPC)
              -> local data / device / scheduler
          <- outputs / metrics / hashes / checkpoints
      -> Audit / Evidence / Report
          -> Auditor / IRB / Sponsor
```

原则：

```text
site 只向外发起连接，平台不依赖入站
代码、参数、任务和身份有明确签名/授权
原始数据留在 site
平台只接收约定的 metadata、hash、指标、产物和日志
结果离开 site 前经过 release policy
每一个跨边界动作都有审计事件
```

---

## 3. 连接拓扑

### 3.1 推荐默认拓扑：outbound site runner

```mermaid
flowchart LR
    W[Researcher / Workbench] -->|submit| P[Platform Control Plane]
    P -->|signed SiteJob| Q[Site Job Queue]
    Q -->|outbound poll| S[Hospital / Lab Site Runner]
    S -->|read-only mount| D[(Local Data / Instrument)]
    S -->|metrics / hashes / checkpoints| P
    P -->|release policy| R[Approved Output]
    P --> A[Audit / Evidence]
    S --> A
```

特点：

```text
不需要医院开放入站
site 主动连接平台
平台只下发经审批的任务
医院侧控制挂载、网络、账号和资源
```

### 3.2 本地工作站

```text
本地 runner 用于：
  公开数据 / 合成数据 / 已获授权的本地数据
  小规模 Scanpy / Python / CLI 任务
  调试和离线验证

边界：
  不把它当作生产临床数据处理环境
  不自动把本机目录上传到平台
  只允许 approved bundle + 只读输入 + 受控输出
```

### 3.3 医院 / 实验室 site

```text
SiteRunner 部署在医院或实验室控制的环境
凭证由 site/平台共同管理
只读数据挂载、白名单网络、任务租约
日志/结果通过 outbound 连接或受控介质回传
```

### 3.4 HPC / 超算

```text
Platform -> HpcAdapter -> scheduler
scheduler -> site worker -> approved code
site worker -> checkpoints / artifacts / metrics
```

必须支持：

```text
scheduler 类型：Slurm / PBS / 其他
队列和配额
CPU / GPU / memory / time limit
bind mount 只读路径
镜像 / environment / runtime
job id / cancel / retry / timeout
checkpoint 和失败分类
资源用量和成本记录
作业完成后的结果回收
```

真实 HPC、quota、bind mount、Nextflow 生产调度目前未验证。

### 3.5 设备 / 仪器 / B4

```text
设备端部署轻量 runner
记录设备序列号、校准版本、运行配置、原始文件 hash
原始数据留在设备或实验室
结果摘要和 hash 回传平台
```

B4 仪器电脑仍在 pre-research，不声称已接入。

### 3.6 本地模型推理与 Model Gateway（硬约束）

默认模型推理位于本地超算 / 医院或数据持有方的受控服务：

```text
Plugin / Agent
  -> SciPal Model Gateway
  -> 本地 HPC / 受控模型 endpoint
```

硬约束：

```text
HARD-06.1
  默认模型 provider 是 local HPC / on-prem / controlled endpoint；
  原始敏感数据不得发往外部云模型。
  本地模型不可用时 fail closed，不自动 fallback 到外部 API。

HARD-06.2
  所有插件/Agent 的模型调用必须经过 Model Gateway；
  插件不得自行绕过 Gateway 直连外部模型。

HARD-06.3
  Model Gateway 在调用前检查 data classification / egress policy；
  无法判定分类或不在 allowlist 的请求必须拒绝。

HARD-06.4
  模型前执行脱敏和 pseudonymization：
    真实样品/分组 ID -> keyed pseudonym / surrogate ID；
    映射表位于受控数据保险库；
    模型输入不得含直接标识符或真实世界信息。

HARD-06.5
  模型调用审计记录：
    provider / model / model version
    plugin / run / task / correlation_id
    data classification / pseudonym map version
    status / token / cost metadata
  不记录原始 prompt / PHI / API key。

HARD-06.6
  “模型调用完成 / BioRun completed”只代表执行状态；
  不等于结果被验证、被人类接受或具有临床有效性。
```

不同插件可以绑定不同模型 endpoint / provider，但默认仍必须是本地或受控模型。外部模型 API 只允许用于明确批准的非敏感场景，并必须有独立 egress policy。

---

## 4. 三种接入深度

### L1：人工登记 / 人工回填

```text
适用：实验室还没有 API、LIMS/ELN 未接、早期试点
人工提交 SOP、步骤、结果、偏差、原始文件 hash 和签名
```

优点：

```text
不依赖医院/实验室系统改造
最快建立审计格式和权责
```

风险：

```text
依赖人工，不能假装是自动采集
必须保留操作者和复核者签名
```

### L2：outbound SiteRunner

```text
适用：医院数据端、实验室电脑、HPC、设备电脑
平台发 signed SiteJob
site 执行、回传结果和审计事件
```

推荐作为临床转化试点默认形态。

### L3：LIMS / ELN / 仪器 API 直连

```text
适用：成熟实验室、已有电子实验记录和仪器接口
自动采集样本、步骤、设备、偏差和结果
```

成本高，需要接口、主数据、时间同步、幂等和权限治理；应最后推进。

---

## 5. 站点、任务和资源模型

### 5.1 ExecutionSite

```text
site_id
kind: workstation / lab / hospital / hpc / device
trust_zone
org_id
site_operator
runner_kind
network_policy
mount_policy
resource_quota
status
last_heartbeat
```

### 5.2 SiteJob / Signed Bundle

```text
site_job_id
execution_site
approved_protocol_hash
task_assignment_id
tool_contract_id / tool_release_id
code_digest
plan_hash
parameters
input_manifest
output_policy
resource_request
expires_at
signature
```

必须验证：

```text
签名
过期时间
站点身份
任务授权
contract / code / plan 一致性
输入 manifest
资源上限
```

### 5.3 运行记录

```text
job_id
site_id
scheduler_job_id
code_digest
image_digest
params_hash
plan_hash
started_at / finished_at
status
resource_usage
checkpoint_refs
artifact_refs
logs refs
error_class / error_code
```

所有字段进入 audit/evidence，不在平台默认记录原始数据正文。

---

## 6. 平台自审计

这是 06 的另一半，不能只看研究人员的动作，不看平台自身。

### 6.1 要审计的对象

```text
平台代码
  版本、commit、release SHA

部署
  镜像 digest、容器/配置版本、部署操作者

迁移
  migration lock、已应用迁移、迁移 hash

配置
  provider、路由、配额、开关、默认策略

密钥 / token
  签发、轮换、撤销、使用范围

权限
  用户、角色、workspace、成员、管理员动作

数据访问
  谁看了什么证据/运行/报告/审计记录

后台任务
  worker、retry、lease、quota、失败

模型调用
  provider / model / version / data classification / egress 拒绝 / 失败

审计链
  写入、校验、导出、失败、锚定

备份 / 恢复
  backup、restore、恢复演练、恢复后完整性校验

事故和回滚
  incident、repair、rollback、retire、配置回退
```

### 6.2 平台事件

```text
platform.deploy.started / completed
platform.config.changed
platform.migration.applied
platform.permission.changed
platform.secret.issued / rotated / revoked
platform.admin_action
platform.backup.completed
platform.restore.verified
platform.rollback.completed
platform.audit_chain.verified
platform.provider.health_changed
platform.policy.changed
platform.model_call.requested / completed / rejected
platform.model_egress.blocked
```

每条事件至少包含：

```text
actor
role
workspace / org
timestamp
before_hash / after_hash
version / commit / image_digest
reason
approval
affected_site / provider / policy
```

### 6.3 现有可复用基础

```text
public.audit_events（统一审计表）
services/audit/chain（HMAC 链）
scripts/verify_audit_chain.py（链校验）
audit-report / readiness
migration lock
架构/路由/代码门禁
provider health
incident/repair 记录
```

但需要补：

```text
平台部署、配置、权限、密钥轮换、备份恢复、回滚事件
外部独立审计导出
审计日志保留和 WORM/离线锚定
平台管理员操作的独立复核
审计链定期校验和失败告警
```

### 6.4 审计系统自身的可信性

```text
审计记录 append-only
写入和修改分权
hash / HMAC 链或等价完整性机制
日志导出与外部锚定
保留策略
访问审计
独立审计员只读
审计失败告警
恢复后校验
```

平台运营方可以运行审计系统，但不能独自证明自己无差错；正式场景需要独立审计、机构治理或外部验证。

---

## 7. 权责边界

| 角色 | 有权 / 负责 | 不能做 |
|---|---|---|
| 医院 / 数据持有方 | 数据访问、本地站、端点安全、密钥和网络 | 不能被平台绕过审批 |
| 实验室负责人 | 实验室 SOP、样本/设备/操作者、湿实验记录 | 不能让 Agent 伪造湿实验 |
| site 运维 / HPC 管理员 | 计算资源、队列、quota、挂载、作业运行 | 不能改变研究方案或数据用途 |
| 平台运营方 | 发布、配置、审计、管理平台运行 | 不能替代数据控制方、研究审批、伦理或临床决策 |
| 研究机构 / 重通院 | 研究发起、模型开发、协调、受控输出使用 | 默认不是数据控制方，不自动成为临床决策方 |
| PI / 研究员 | 方案、任务、数据申请、研究执行 | 不能代替最终治理审批 |
| AI 编排器 | 拆解、路由、汇总、提示缺口 | 不能批准方案、不能执行真实湿实验 |
| 生信 / 医学 Agent | 受控计算、研究级解释、产出证据 | 不能自批、不能改方案、不能伪造结果 |
| 临床医生 | 临床解释和临床决策 | 不能被平台或 Agent 替代 |
| 审计员 / 外部审核方 | 只读审计、抽样、验证 | 不能改原始审计记录 |

### 7.1 三条边界

```text
平台运营方不是数据控制方、研究审批方或临床决策方。
HPC / site 运维不是研究方案批准方，不拥有代码/数据的最终治理权。
AI 是执行和审计对象，不是审批者或外部审计员。
```

---

## 8. 失败、恢复和隔离

```text
网络断 -> 任务 lease 超时 -> queued/retry，不丢状态
site 离线 -> job queued/blocked，不伪造完成
资源不足 -> 排队/quota拒绝，不绕过限制
工具失败 -> ExecutionIncident -> RepairRecord -> 人工/worker 流程
checkpoint 失败 -> 保留上一步，不重写旧 run
权限/密钥错误 -> 拒绝执行，不降级为普通 tool_error
平台部署失败 -> 回滚，保留旧版本和旧证据
审计链失败 -> 停写/告警/导出/人工检查，不静默继续
```

失败分类：

```text
transient_infra
resource
systematic_code
data
QC
input/contract
governance/security
```

### 8.1 运行时 Operation / 幂等 / 副作用（硬约束）

Task 级 retry 只负责调度；真正的副作用安全以 Operation 为幂等单元：

```text
Task -> Attempt -> Operation -> Receipt
```

以下为已确认约束：

```text
HARD-06-R1 Operation 级幂等
  幂等单元不是 Task，也不是 Attempt，而是 Operation。
  Task 可以有多个 Operation；
  同一 Operation 跨多次 Task/attempt 保持同一个 idempotency_key。

HARD-06-R2 ToolContract / PluginManifest 声明 effect
  每个 action 必须声明：
    effect_class: read_only | idempotent_write | external_side_effect | irreversible
    idempotency_support
    idempotency_key_required
    receipt_schema
    cancel_semantics
    compensation_supported
    external_operation_id_field

HARD-06-R3 幂等记录持久化
  调用副作用前必须持久化 submission intent 和 idempotency_key；
  不得只依赖内存 dict / Redis / worker 局部变量；
  Operation / attempt / receipt 可重启后恢复和对账。

HARD-06-R4 retry 分类
  transient -> 按策略重试；
  permanent / input / contract / auth -> failed，不重试；
  unknown_outcome -> 禁止自动重试，先查询/对账；
  side_effect_conflict -> 拒绝并告警；
  worker 不能把所有异常统一 retry。

HARD-06-R5 cancel 语义
  cancel_requested 不等于已取消；
  已 committed 的 Operation 不能显示为 cancelled；
  只能标记 committed / cancel_not_possible / compensation_required /
  manual_intervention，并保留 receipt。

HARD-06-R6 compensation
  是否可补偿由 ToolContract 声明；
  不等于自动回滚；
  不可逆动作（湿实验、样本、临床动作等）禁止自动补偿；
  补偿本身也要记录 request/result/receipt。

HARD-06-R7 模型调用重试
  模型调用重试属于新的 attempt；
  不覆盖旧输出/evidence；
  受 token / cost / timeout budget 限制。

HARD-06-R8 Personal 副作用边界
  Personal 默认只允许本地/公开/沙箱动作；
  真实 HPC / ELN / 湿实验等高风险副作用默认留在 Enterprise/受控环境；
  若未来开放，必须经过同样的 Operation 幂等和 human gate。
```

建议的最小持久化对象：

```text
runtime_operations
  operation_id
  workspace_id
  task_id
  attempt_id
  tool_release_id
  effect_class
  idempotency_key
  status
  external_operation_id
  receipt_json

runtime_operation_attempts
  operation_id
  attempt
  started_at
  finished_at
  error_class
  status

runtime_receipts
  operation_id
  receipt
  receipt_hash
  external_operation_id
```

HPC 提交如果超时，先按 `idempotency_key` / job 标识查询；无法确认时进入 `unknown_outcome` / 对账，不能盲目重复 submit。

---

## 9. 与 04 / 05 的接口

```text
04 的 AccessLease / CohortManifest / OutputRelease
  -> 05 的 TaskAssignment / ApprovedProtocol
  -> 06 的 Signed SiteJob / ExecutionSite / SiteJob / HPC adapter

06 的 site job / checkpoint / artifact hash
  -> 05 的任务执行证据
  -> 04 的 OutputRelease / DisclosureRecord
  -> Evidence / Report / Audit
```

06 不能自行决定：

```text
数据是否可用（04）
研究方案是否批准（05）
任务是否属于方案范围（05）
临床结论（医生）
```

05 不能自行决定：

```text
网络是否可达（06）
site 能否运行（06）
HPC quota 是否足够（06）
平台是否被正确部署（06）
```

---

## 10. 当前实现状态和缺口

### 10.1 已存在的本地基础

```text
ExecutionSite / SiteJob / signed bundle
SiteRunner / outbound client
run steps / checkpoints
adapter / fake HPC
ToolContract / ToolRelease
incident / repair / checkpoint resume
audit-report / readiness
migration lock / architecture gates
audit_events HMAC 链与 verify_audit_chain
provider health
```

### 10.2 明确未验证

```text
真实医院 site
真实实验室 LIMS / ELN
真实仪器（B4 仍 pre-research）
真实 Nextflow / HPC 集群
真实 quota / bind mount
真实多站点网络
真实医院防火墙 / 身份系统
平台自审计的完整事件覆盖
外部独立审计和 WORM 锚定
```

### 10.3 设计原则

```text
先证明控制和审计链，再扩展接入面
先人工/manual fallback，再自动接口
先只读、最小权限、outbound，再考虑更深接入
先单站点，再多中心
先公开/合成/去标识数据，再临床真实数据
```

---

## 11. 分阶段推进

### Phase 0: 本地基础设施与自审计基线

```text
本地 workstation / platform server
signed bundle
site job
audit event / hash chain
部署、配置、迁移、权限事件
```

### Phase 1: 单站点 outbound SiteRunner

```text
研究员电脑或单个实验室电脑
只读公开/合成数据
人工回填
checkpoint / incident / repair
```

### Phase 2: 医院 / 实验室 site

```text
医院数据端
DUA / IRB / AccessLease
LIMS/ELN 人工或 adapter
湿实验记录
```

### Phase 3: HPC / 超算

```text
slurm/pbs adapter
quota / bind mount / image
checkpoint / failure
平台资源事件审计
```

### Phase 4: 多站点与外部审计

```text
多中心 site
transfer receipt
audit export
external auditor
WORM/离线锚定
```

---

## 12. 入职后需要确认的问题

```text
1. 医院/实验室/HPC 分别由谁运维、谁有站点管理员权限？
2. 是否允许 outbound 连接？是否允许内网代理/专线？
3. 数据挂载方式、只读策略、数据目录和网络访问白名单？
4. 代码镜像、环境、依赖和许可证如何管理？
5. HPC scheduler、quota、队列、GPU/CPU/内存限制是什么？
6. LIMS/ELN/仪器有没有 API，还是先人工登记？
7. 平台部署、配置、密钥、权限、备份由谁审计？
8. 审计日志保留多久，是否要求 WORM/外部锚定？
9. 平台管理员和外部审计员如何分权？
10. 真实临床/实验室数据接入前需要哪些 DUA/IRB/安全评审？
```

---

## 13. 设计验收标准

```text
site 只向外连接，不依赖入站
代码/参数/任务可签名并验证
原始数据不默认离开 site
只读挂载和最小权限可证明
HPC 作业可追踪到 scheduler_job_id
checkpoint / artifact / log 有 hash
执行失败能分类和恢复
平台部署/配置/权限/迁移/备份/回滚有审计事件
审计链可校验、可导出、可独立验证
平台运营方不能独自完成所有审批和审计
真实未验证项被明确标注
默认模型在本地/受控环境，敏感数据不进入外部模型
Model Gateway 强制 data classification / egress policy，插件不能绕过
模型输入无直接标识符；样品/分组名为 keyed pseudonym
模型调用审计不记录原始 prompt / PHI / API key
执行完成状态与人工接受状态分离
Task / Attempt / Operation / Receipt 分离，Operation 级幂等
ToolContract / PluginManifest 声明 effect_class 和幂等/取消/补偿语义
Operation / attempt / receipt 持久化，不依赖内存幂等
worker 按 transient / permanent / unknown_outcome 分类重试
unknown outcome 先对账，不自动重试；committed 不显示 cancelled
模型调用重试为新 attempt，不覆盖旧 evidence
```

---

## 14. 一句话总结

```text
06 是“把经审计的研究任务送到真实计算和实验环境，
并让平台自身也处于审计之下”的基础设施控制面。
```

它支撑 05 的治理闭环，也支撑 04 的数据访问边界；但它不是研究审批、伦理审批、临床决策或外部合规本身。

---

## 15. 相关设计：平台信任与第三方审计

平台自身可信性、多租户、安全运维、证据链防篡改和第三方审计，见：

- [07 平台多租户、信任边界与第三方审计——详细设计方案](07-platform-tenancy-trust-and-third-party-audit-design.md)
