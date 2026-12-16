# 转化医学临床数据访问与审计——详细设计方案

> 日期：2026-12-15  
> 状态：design_only / 未实现 / 未接入任何医院或重通院数据  
> 目的：定义临床转化场景下，数据如何接入审计控制面，以及各方的权责边界。  
> 依赖：入职后与医院、重通院、伦理/数据治理部门协调；需要 DUA、IRB、数据治理、站点部署和法律/质量体系共同确认。当前阶段只做设计，不实现、不验证、不宣称合规或临床可用。

---

## 1. 结论先行

临床转化场景下，审计系统不应成为“医院数据上传中心”，也不应成为一个新的临床决策系统。

应坚持：

```text
原始数据留在数据持有方
代码和参数经审批后送到数据端执行
审计系统记录数据资产、使用权、计算过程、输出披露和异常
研究院只接收经过授权的输出
```

它要回答的核心问题不是“患者有什么病”，而是：

```text
谁在什么授权下，
使用了哪个数据快照，
运行了哪个版本的代码和参数契约，
在医院或设备端产生了什么输出，
谁批准了这个输出离开数据持有方。
```

---

## 2. 与现有能力的边界

本项目已有的四类能力不能被混为一谈：

| 能力 | 处理对象 | 主要职责 | 不负责 |
|---|---|---|---|
| 文献 RAG | 公开论文、综述、指南 | 查找和引用公开知识 | 不读取患者数据，不做临床诊断，不代替伦理审批 |
| 生信 Agent | 被授权访问的数据 | 执行生物信息流程、产出定量结果和证据 | 不拥有数据，不决定数据用途，不批准数据输出，不签署临床结论 |
| 实验室管理 Agent | 样本、订单、试剂、仪器、QC、LIMS 操作 | 记录实验室运行和样本/设备状态 | 不跨机构访问患者数据，不做临床决策，不批准数据披露 |
| 临床转化数据访问与审计控制面 | 数据资产、授权、访问租约、计算请求、披露记录 | 管数据在哪里、谁可用、能怎么用、什么能离开、全过程审计 | 不搬原始数据，不替代医院数据治理，不做临床诊断，不替代 IRB/DUA |

### 2.1 本题目标不是“临床 Agent”，而是“数据访问与披露控制面”

```text
Literature RAG       : 公共知识
Bioinformatics Agent : 受控计算
Lab Management Agent : 实验室内运行
Clinical Data Audit  : 数据权利、访问、计算、披露和审计
```

临床转化数据审计控制面可以复用：

```text
ExecutionSite / DataAsset
SiteJob / signed bundle / SiteRunner
ToolContract / ToolRelease
Validation / Promotion / Incident / Repair
Evidence / Claim / Review / Report
```

但必须新增或明确以下对象：

```text
DataUseAgreement / ConsentProjection / EthicsApproval
AccessLease / QueryTicket
CohortManifest
OutputReleasePolicy / DisclosureRecord
TransferReceipt
DataGovernanceIncident
```

这些对象不是新的 evidence 或 claim，不建立第二套仲裁系统。

---

## 3. 参与方和权责

### 3.1 角色定义

```text
参与者 / 患者
  同意参加研究；其 consent 范围是数据使用的边界。

医院 / 数据持有方（Data Controller / Custodian）
  拥有原始临床数据；负责身份映射、去标识化、数据质量和数据访问批准。
  去标识化密钥原则上由医院或受托方保管，不上传平台。

伦理委员会 / IRB / 数据治理委员会
  审查研究目的、方案、consent、风险、数据使用和对外披露。
  伦理批准不等于技术运行批准，技术运行还要由医院数据所有者批准。

研究机构（例如重通院，作为协调中心 / 研究发起方 / 模型开发方）
  提出研究问题、研究方案、分析代码和验证计划；
  通常接收去标识化输出和审计报告；
  不默认拥有原始患者数据，不默认成为数据控制方。

平台运营方
  提供审计、证据、流程和执行控制面；
  不拥有临床数据，不决定数据用途，不批准披露，不做临床解释。

医院侧站点执行方
  运行经过批准的 signed bundle；
  不能修改代码、参数、数据范围或输出策略。

生信 Agent / Worker
  在授权 site 内执行 ToolContract；产生 metrics、artifacts、QC 和 error。
  不能批准数据访问，不能决定披露，不能修改 consent。

实验室管理 Agent
  管样本和实验室内操作；不能访问其他机构患者数据，不能批准跨机构输出。

临床医生 / 临床团队
  负责临床解释和临床决策；
  研究输出不自动变成诊断或治疗建议。

审计员 / 外部审核方
  阅读证据和审计记录；不修改原始记录。
```

### 3.2 决策权矩阵

| 决策 | 主要批准方 | 执行方 | 平台角色 | 不能被谁替代 |
|---|---|---|---|---|
| 研究目的、研究方案 | 研究机构 + IRB | 研究团队 | 记录版本和审批 | Agent、平台运营方不能代替 |
| DataUseAgreement / DUA | 医院 + IRB/数据治理 | 法务/数据管理 | 存证和约束 | 平台不能自动签署 |
| 患者 consent 覆盖判断 | 医院/伦理依据原始 consent 判断 | 数据管理 | 记录 ConsentProjection | 不能用“研究通用同意”覆盖 |
| 数据使用批准 | 医院数据控制方 / 数据访问委员会 | 数据管理 | 生成 AccessLease | 研究机构不能自批 |
| 数据资产登记 | 数据持有方 / site | site connector | 保存 metadata/hash/定位 | 不能上传原始数据替代登记 |
| 代码和 ToolContract 批准 | 平台人工 reviewer（必要时医院共同批准） | 平台 | 冻结 hash、记录审批 | Agent 不能自批 |
| 医院侧代码执行 | 数据持有方按 DUA/lease 授权 | site runner | 签名 bundle + 执行审计 | 代码不能直接跨边界乱跑 |
| 输出离开数据端 | 数据持有方 + DUA/伦理规则 | site / data steward | DisclosureRecord 约束 | 研究院不能单方决定 |
| 临床解释和临床决策 | 具备资质的临床医生 | 临床团队 | 不参与 | 平台、RAG、Agent 不能替代 |
| 数据治理事件处置 | 医院数据控制方 / 伦理 / 法务 | 数据治理团队 | 记录和隔离 | 不能只当作普通 run failure |

### 3.3 重通院的定位

对于重庆通用智能研究院这类研究机构，建议默认定位为：

```text
研究发起方
分析方法和模型开发方
协调中心
受控输出使用方
```

而不是默认定位为：

```text
医院数据控制方
患者数据集中持有方
临床诊断责任方
自动审批方
```

除非后续有明确的 DUA、数据控制关系、伦理批准和法律责任约定，否则重通院不应接收患者级原始数据或直接标识符。

---

## 4. 数据接入的六种形态

### 4.1 元数据/指针登记

不接原始数据，只登记数据资产：

```text
source_system
owner
data_asset_id
source_record_id / accession
data_class
schema / version
locality
sha256
consent_scope
retention
```

适用：

```text
HIS / EMR
LIS
PACS
病理系统
测序仪
流式细胞仪
生物样本库
临床试验 EDC
```

### 4.2 去标识化队列清单

接收的是 cohort manifest：

```text
CohortManifest
  protocol_version
  inclusion/exclusion criteria
  deidentification_version
  field_whitelist
  cohort_hash
  data_cutoff
  consent_scope
  minimum_cell_count_policy
```

原始数据不离开医院。平台只能看到队列的计数、版本、hash 和使用范围。

### 4.3 医院侧计算（Compute-to-Data）

```text
重通院发起 DataUseRequest
  -> 医院/IRB/数据治理审批
  -> AccessLease
  -> approved ToolContract + plan + signed bundle
  -> 医院 site 执行
  -> 输出摘要 / metrics / artifact hash / attestation
  -> OutputRelease 审核
  -> DecisionTrace / Evidence / Report
```

这是临床转化最推荐的默认形态。

### 4.4 联邦聚合查询

不返回患者级数据，只返回：

```text
count
aggregate
stratum summary
QC summary
```

需要：

```text
QueryTicket
minimum cell count
privacy budget / suppression
explicit permitted fields
```

不允许多次查询拼回个体。

### 4.5 设备/仪器端执行

复用现有 B4/设备端思路：

```text
经审计的代码和参数送到设备电脑
记录设备序列号、校准版本、运行配置
原始文件留在设备或医院本地
只返回摘要、hash、QC 和经批准的结果
```

### 4.6 多中心联合研究

每个中心是独立 site：

```text
center A local data
center B local data
center C local data
```

只交换：

```text
队列 manifest hash
聚合结果
模型输出摘要
QC
传输接收凭证
审计证明
```

患者级记录默认不跨中心合并。跨中心患者级 linkage 需要单独的 DUA、伦理批准、密钥托管和审计方案。

---

## 5. 目标数据流

```mermaid
flowchart LR
    R[Research team / 重通院] -->|DataUseRequest| H[Hospital data owner]
    R -->|Protocol / Code / ToolContract| P[Platform audit control plane]
    H -->|Consent check / DUA / AccessLease| P
    P -->|Signed SiteJob bundle| S[Hospital site runner]
    S -->|Local data, read-only| D[(Hospital raw data)]
    S -->|Only approved output, metrics, hashes| P
    P -->|OutputReleasePolicy| H
    H -->|DisclosureRecord| R
    P -->|Evidence / DecisionTrace / Report| A[Auditor / IRB / sponsor]
```

边界规则：

```text
Raw data: hospital/site only
Platform: metadata, lease, plan, contract, hashes, evidence
Research institute: approved outputs and audit evidence only
```

---

## 6. 核心对象设计

### 6.1 ClinicalDataAsset

扩展现有 `DataAsset` 的临床版本：

```text
data_asset_id
owner_institution
data_controller
source_system
source_record_id / accession
data_type
schema_version
locality
sha256
deidentification_version
consent_scope_ref
purpose_ref
retention_policy
```

不存患者姓名、身份证号、联系方式、完整病历原始文本或可重新识别密钥。

### 6.2 DataUseAgreement

```text
dua_id
research_institute
data_owner
protocol_version
purpose
permitted_data_types
permitted_fields
permitted_analysis
output_release_policy
retention
sub-processor restrictions
effective_from / effective_to
signed_by_institution
```

### 6.3 ConsentProjection

不是完整的原始 consent 文本，而是：

```text
consent_id
cohort_id
allowed_purposes
allowed_data_types
allowed_outputs
withdrawal_status
valid_from / valid_to
projection_hash
```

Consent 的解释权和原始文本由医院/伦理掌握。

### 6.4 AccessLease

```text
lease_id
request_id
data_asset_id / cohort_id
principal
purpose
site_id
allowed_fields
allowed_code_hash
allowed_contract_hash
expires_at
revocable
```

### 6.5 CohortManifest

```text
cohort_id
protocol_version
inclusion_count
deidentification_version
field_whitelist
cohort_hash
data_cutoff
consent_scope
```

### 6.6 QueryTicket

```text
query_ticket_id
request_id
purpose
query_definition
aggregate_only
minimum_cell_count
privacy_budget
allowed_output_fields
expires_at
```

### 6.7 OutputReleasePolicy / DisclosureRecord

```text
allow_aggregate_only
allow_patient_level? = false (default)
minimum_cell_count
suppress_small_cells
allow_free_text? = false
allowed_formats
reviewed_by
disclosed_at
recipient
```

`DisclosureRecord` 是“什么结果被允许离开数据持有方”的审计对象。

### 6.8 TransferReceipt

```text
transfer_id
from_site
to_institution
manifest_hash
encrypted
transfer_method
sent_at / received_at
integrity_check
chain_of_custody
```

### 6.9 DataGovernanceIncident

和普通 `ExecutionIncident` 分开，因为处置路径不同：

```text
unauthorized access
consent mismatch
wrong disclosure
re-identification risk
transfer integrity failure
retention/deletion failure
```

执行失败仍使用现有 `ExecutionIncident / RepairRecord`；数据治理事件需要医院/伦理/法务的独立处置和组织通报，不能只按普通 run failure 关闭。

---

## 7. 生命周期与状态机

### 7.1 数据使用请求

```text
submitted
  -> institutional_review
  -> ethics_review
  -> approved / conditional / rejected
  -> active
  -> expired / revoked
```

### 7.2 AccessLease

```text
issued
  -> active
  -> expired
  -> revoked
```

### 7.3 Compute/Disclosure

```text
requested
  -> site_job_created
  -> running
  -> completed / failed
  -> output_pending_review
  -> released / redacted / rejected
```

### 7.4 普通执行失败与数据治理事件

```text
ExecutionIncident:
  run/step failure -> RepairRecord -> checkpoint resume -> close

DataGovernanceIncident:
  access/consent/transfer/disclosure incident
    -> hospital data governance / ethics / legal
    -> contain / investigate / correct / notify if required
    -> close with evidence
```

不得把数据治理事件自动降级成普通 `tool_error`。

---

## 8. 审计事件和证据字段

每次关键动作记录：

```text
event_type
actor
workspace / organization
role
purpose
data_asset_id / cohort_id
consent_scope
dua_id
lease_id
site_id
tool_id / tool_version
contract_id / contract_hash
code_digest
plan_hash
input_manifest_hash
output_artifact_hash
disclosure_id
human_approval
timestamp
```

必须保留：

```text
谁提交
谁审核
谁批准
谁执行
谁披露
谁关闭
使用了哪个数据快照
使用了哪个版本代码
```

不存原始患者数据，只存必要的元数据、hash、引用和审计事件。

---

## 9. 安全与隐私边界

```text
平台默认不集中存储原始 PHI
原始数据留在医院、样本库、影像中心或设备端
去标识化密钥由医院或受托方持有
平台不接收直接标识符
AccessLease 有时效、可撤销、最小权限
site job 只读挂载，不允许任意 shell
代码和参数必须绑定 approved ToolContract / ToolRelease / plan
输出必须经过 OutputReleasePolicy
小样本单元格抑制和聚合输出优先
所有导出、传输、披露有审计记录
保留/删除按 DUA 和法规定义，删除也留 receipt
```

允许的例外必须单独审批，不应通过改配置或临时参数绕过。

### 9.1 模型输入与伪匿名化（硬约束）

以下约束不允许用插件配置、临时参数或“默认关闭”绕过：

```text
HARD-04.1
  默认模型位于本地超算或数据持有方的受控服务；
  原始敏感数据不得发送给外部云模型。
  没有本地/受控模型时必须 fail closed，不能自动 fallback 到外部 API。

HARD-04.2
  原始敏感数据不得进入大模型。
  模型前必须是受控 study view、聚合特征或去标识化特征；
  原始 PHI、基因组原始数据、受控影像等仍留存在数据持有方或受控环境。

HARD-04.3
  进入模型前，样品名、分组名等标识必须替换为 per-study keyed pseudonym
  或随机 surrogate ID。
  禁止只使用普通无密钥 hash；普通 hash 可能被反查。
  真实 ID <-> pseudonym 映射只存放在受控数据保险库。

HARD-04.4
  映射表、真实患者/样本 ID、API key 不得进入：
    模型 prompt / context
    模型日志
    审计事件
    普通前端页面
  查看映射本身也必须审计。

HARD-04.5
  模型输入必须经过 allowlist / 脱敏检查，至少去除：
    姓名、MRN/就诊号、证件号、电话、邮箱、地址、真实日期、
    原始文件名/路径、自由文本中的标识符、真实医院/医生信息。

HARD-04.6
  hash 掉名字不等于匿名化。
  genomic / clinical data 仍可能被再识别；
  高风险数据只做本地计算，模型只接收聚合结果或受控特征。
```

模型输入边界必须由统一的 Model Gateway / Data Egress Policy 强制执行，不能依赖每个插件自行遵守。模型调用审计只记录：

```text
provider / model / model version
plugin / run / task / data classification
pseudonym map version
call status / token / cost metadata
```

不得记录原始 prompt、真实 sample ID 或患者信息。

---

## 10. 与现有 ToolContract / Validation 的衔接

临床转化不是把模型跑一遍就结束：

```text
ToolContract
  -> ToolRelease
  -> validation / promotion
  -> clinical protocol
  -> site execution
  -> output release
  -> evidence / report
  -> incident / repair / version change
```

模型或代码变更必须：

```text
新 code_digest / 新 ToolRelease / 新 contract_hash
旧 validation 失效或需要重新验证
旧 run / 旧输出 / 旧证据保留
```

临床研究输出（research use）与临床决策（clinical use）必须分开：

```text
research evidence: 可用于研究结论、论文、内部评审
clinical decision: 必须由有资质临床医生作出，不自动由平台生成
```

平台不宣称已经满足 GCP、ALCOA+、ISO 13485、IEC 62304 或 SaMD 要求；这些需要专门的质量体系、法律和监管确认。

---

## 11. 分阶段推进建议

### Phase 0：治理和合同设计

```text
明确数据控制方和数据使用方
明确重通院、医院、伦理、平台运营方的角色
完成 DUA、IRB、数据治理制度草案
确认哪些数据可以出医院，哪些永远不出
```

### Phase 1：只接元数据

```text
DataAsset 注册
CohortManifest
ConsentProjection
AccessLease
不接收原始数据
```

### Phase 2：回顾性去标识队列，医院侧计算

```text
医院 SiteRunner
signed bundle
只接输出和证据
```

### Phase 3：多中心联合分析

```text
TransferReceipt
联邦聚合
中心间审计对账
```

### Phase 4：临床转化和质量证据

```text
外部队列验证
模型版本管理
发布后监测
incident / CAPA / 变更控制
临床使用另行审查
```

---

## 12. 当前阶段明确不做的

```text
不实现医院连接器
不接收患者数据
不部署医院 site
不建立跨机构患者级数据库
不声称已完成 IRB / DUA / 合规
不把研究输出变成临床诊断
不让 Agent 或平台自动批准数据访问
不把“模拟数据”当成临床验证
```

本方案只定义目标、权责、对象、数据流和推进条件；具体实现需要入职后与医院、重通院、伦理、法务、数据治理和 site 运维共同确认。

---

## 13. 入职后需要确认的问题

```text
1. 数据控制方是谁：医院、重通院，还是联合项目？
2. 重通院是研究发起方、模型开发方，还是数据控制方？
3. 医院有哪些源系统：HIS/EMR、LIS、PACS、病理、测序、EDC、样本库？
4. 现有 consent 是否覆盖二次使用、跨机构分析和模型训练？
5. 去标识化标准、密钥托管、重新识别风险由谁负责？
6. 允许什么输出：聚合结果、模型分数、特征、图像、自由文本？
7. 是否允许患者级数据跨中心合并？
8. 医院侧网络、site runner、存储和审计日志如何部署？
9. DUA、IRB、数据治理委员会的实际审批流程是什么？
10. 临床与科研边界、模型发布和临床使用的法规路径是什么？
```

---

## 14. 设计验收标准

```text
原始数据不出数据持有方
每个数据访问都有 purpose / consent / transaction
平台不存直接标识符
代码和参数有 contract_hash / code_digest
输出有 OutputReleasePolicy 和 DisclosureRecord
执行失败和数据治理事件有不同处置路径
人类审批链完整
Research use 与 clinical use 明确分离
审计员能从输出回溯到数据 manifest / 代码 / contract / approval
默认模型在本地/受控环境，敏感数据不进入外部模型
模型输入无直接标识符；样品/分组名为 keyed pseudonym
映射表不进入模型、日志、审计和普通前端
Model Gateway 强制执行 data classification / egress policy
模型调用审计不包含原始 prompt / PHI / API key
```

本方案不是运行手册，也不是合规声明；它是入职后开展医院、重通院联合设计时的权责和技术边界基线。

---

## 15. 相关设计：研究方案治理与执行编排

本方案只覆盖数据访问与披露控制面；研究方案如何多角色审阅、修订、共识、冻结并拆解执行，见：

- [05 研究方案治理、审阅与执行编排——详细设计方案](05-research-protocol-review-and-execution-audit-design.md)
- [06 研究执行基础设施与平台自审计——详细设计方案](06-research-execution-infrastructure-and-platform-audit-design.md)
