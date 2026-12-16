# 开发者、维护者与 Agent 代码能力——权限边界详细设计方案

> 日期：2026-12-15  
> 状态：design_only / 未实现 / 尚未完成平台级细粒度 RBAC、Agent 身份和代码沙箱隔离  
> 文档编号：08  
> 定位：平台开发、工具接入、DSH/Code Agent 代码能力、维护运维和审批权的边界。  
> 依赖：入职后与重通院、医院信息中心、平台运维、安全、法务和工具维护方共同确认；当前阶段只做设计。

> 2026-12-16 补充：个人版 / 企业版双形态与仓库拆分计划见第 16 节。

---

## 0. 一句话

```text
代码能力不是账号权限，
构建能力不是发布能力，
发布能力不是审批能力，
审批能力不是审计能力。
```

DSH / Code Agent 可以写候选代码，但不能像开发者一样拥有平台全量改写权、生产发布权、审批权和审计权。

---

## 1. 问题定义

在接入新的生信工具时，开发者或 Agent 会接触：

```text
工具文档
ToolContract
代码 workspace
代码 patch
测试
SBOM / license
ToolRelease
validation
生产运行环境
```

必须区分：

```text
写代码
测试代码
提交代码
审阅代码
批准 ToolContract
批准 ToolRelease
部署
运行
看数据
改审计
```

不能让一个“开发者”角色把这些权力全部合并。

### 1.1 设计原则

```text
1. 最小权限：只给完成任务所需的最小能力。
2. 环境隔离：开发 / 沙箱 / 生产分开。
3. 职责分离：作者、审阅者、批准者、发布者、审计者分开。
4. 禁止自审：代码作者不能批准自己的代码；工具接入者不能批准自己的 ToolRelease。
5. 身份独立：Agent 使用独立的 delegated identity，不使用个人 session / 长期 token。
6. 产物不可信：Agent 产出只是候选 patch，不是生产事实。
7. 全程审计：代码、命令、patch、测试、批准、部署、运行都有 trace。
```

---

## 2. 角色拆解

| 角色 | 主要职责 | 不能做 |
|---|---|---|
| 平台开发者 | 修改平台 API / service / UI / migration / tests，提交 PR | 不能直接部署生产、不能自审、不能改审计、不能看原始数据 |
| 平台维护者 / 运维 | 发布、配置、恢复、扩容、执行迁移 | 不能决定研究方案、不能批准工具、不能删审计 |
| 工具接入者 | 在 code workspace 里适配工具、写测试、生成 derivation | 不能改平台核心边界、不能直接发布 ToolRelease、不能自审 |
| DSH / Code Agent | 在受限 workspace 读写候选代码、运行 allowlist 测试、产出 patch | 不能拿开发全权限、不能访问 secret、不能写生产、不能审批 |
| 工具审阅者 | 审 ToolContract、代码 diff、tests、SBOM | 不能同时是作者，不能自审，不能代替运维部署 |
| 平台安全 / 审计 | 监控、评估、审计、取证 | 不能改研究数据、不能单方删除审计、不能代替研究/临床决定 |
| 租户管理员 | 管理本租户成员、project、角色 | 不能改平台代码、不能跨租户、不能关闭平台审计 |
| 外部工具开发者 | 在隔离工作区提交候选工具代码 | 不能直接访问生产、医院数据或其他租户 |
| 外部审计员 | 只读、限时、范围受控的审计 | 不能写状态、不能做业务审批 |

### 2.1 权力不能合并

```text
平台开发者 ≠ 平台维护者 ≠ 平台安全
工具接入者 ≠ ToolContract 审批者 ≠ ToolRelease 审批者
DSH ≠ 代码作者 ≠ 代码审阅者 ≠ 工具批准者
租户管理员 ≠ 平台管理员
数据库管理员 ≠ 审计管理员
外部审计员 ≠ 平台运营方
```

---

## 3. 能力模型

建议使用 capability，而不是只有“角色 = 开发者”。

### 3.1 代码与工具能力

```text
code:workspace:read
code:workspace:write
code:workspace:test
code:workspace:patch
codeworkspace:create
code:derivation:submit
tool:docs:read
tool:contract:draft
tool:contract:submit
tool:release:draft
tool:release:submit
```

### 3.2 审批能力

```text
tool:contract:approve
tool:release:approve
validation:approve
report:signoff
```

这些能力必须和作者能力分离：

```text
author != approver
agent != approver
tool_integrator != tool_contract_approver
tool_integrator != tool_release_approver
```

### 3.3 平台与生产能力

```text
platform:code:write       （只能写分支 + PR）
platform:deploy:stage
platform:deploy:prod
platform:migration:plan
platform:migration:apply
platform:config:write
platform:secret:read
platform:audit:read
platform:audit:admin
```

### 3.4 禁止默认给 Agent 的能力

```text
production:write
production:deploy
db:write
db:migrate
secret:read
auth:admin
audit:write
audit:delete
tenant:admin
raw_data:read
tool:contract:approve
tool:release:approve
```

### 3.5 AI 辅助与人类裁决（硬约束）

AI / Agent 的结果是辅助分析、候选解释和资料，不是最终裁决：

```text
HARD-08.1
  AI / Agent 只能提供辅助分析、候选结论和证据；
  最终结论、批准和签字由有资格的 human 作出。
  Agent 不能自批、不能自签、不能自己宣布科学有效性。

HARD-08.2
  状态必须分开：
    execution_status
    validation_status
    review_status
    human_decision
    approval_status
  completed / succeeded 不等于 accepted。

HARD-08.3
  ToolContract / ToolRelease / Report / arbitration / incident 的关键动作
  必须由 human 通过 human gate；
  Agent 只能提议，不能批准或关闭。

HARD-08.4
  每次人类裁决必须记录：
    human actor / role
    decision: accepted | rejected | needs_more_evidence | rerun | escalate
    reason
    evidence_refs
    timestamp
    conflict / condition（如有）

HARD-08.5
  Personal 模式允许 owner 自批，但必须显式标记为 personal_self_approval；
  Enterprise 关键变更必须按 maker-checker / 角色分离执行。
```

---

## 4. DSH / Code Agent 的能力边界

当前运行时没有外部 runtime Agent Orchestrator。DSH 或类似 DSH 只作为构建时的 coding orchestrator，用于平台开发、Bio Agent/插件接入和算法改写；它不进入 runtime task、evidence 或 audit 事实。

### 4.1 可以做什么

```text
读取 base snapshot 和本次 task 允许的输入
在 code workspace 写候选代码
写测试 / 生成 patch
在允许的 sandbox 中运行测试
生成 SBOM / license / dependency 信息
提交 CodeDerivation
生成 audit trace 和 change manifest
```

### 4.2 不能做什么

```text
不能使用开发者的个人 session
不能获取长期 token
不能读取生产数据库
不能读取租户密钥 / 平台私钥 / 审计私钥
不能直接写生产文件系统
不能直接部署
不能直接改平台 auth / tenant / audit / migration
不能访问原始患者数据
不能批准 ToolContract / ToolRelease
不能把候选 patch 自动变成生产事实
```

### 4.3 沙箱要求

```text
独立 workspace / container
base snapshot 只读、copy-on-write
不挂载生产目录
不挂载租户密钥、凭据、数据库
path allowlist
shell / 命令 allowlist
网络 allowlist
CPU / memory / time limit
临时环境，结束后销毁
所有写文件、命令、patch、测试有 trace
```

建议的禁止路径：

```text
deploy/sql/
services/audit/
services/tenancy/
routes/auth*
secrets/
.env*
生产 DB / 生产 API 配置
```

这些路径不应由普通工具接入者或 DSH 直接写；如有必要，必须走平台开发者 + 独立审阅 + 发布流程。

### 4.4 DSH 构建平面已确认约束

以下 5 条作为 DSH / 类似 coding orchestrator 的已确认边界：

```text
HARD-08-DSH.1 审计范围
  SciPal 记录：
    code task / workspace / base snapshot
    patch hash
    test / CI 结果
    human review / approval
    CodeDerivation / ToolRelease
  DSH 内部对话、模型调用和工具事件只作为可选补充 trace；
  不进入 runtime task / evidence / audit 事实。

HARD-08-DSH.2 分支与 PR
  DSH 可以在 sandbox 中创建候选 branch / PR；
  不能合并、部署、修改生产配置、调用生产系统；
  merge、deploy、ToolRelease 必须由 human 和构建链批准。

HARD-08-DSH.3 沙箱与网络
  只运行 allowlist 测试；
  只能在 sandbox 中访问 allowlist 依赖；
  不得访问医院数据、生产数据库、生产密钥或未批准网络；
  不得发布到外部包仓库、镜像仓库或运行环境。

HARD-08-DSH.4 幂等
  CodeDerivation / release candidate 以
    base snapshot + patch hash + test/CI 结果（及环境）
  作为候选身份和去重依据；
  同一候选重复提交不得产生重复的 CodeDerivation / ToolRelease；
  release 仍使用不可变 release id 和 human approval。

HARD-08-DSH.5 代码 / IP 的模型边界
  不向 DSH 或其模型发送患者数据或原始医院数据；
  代码、内部算法和 IP 按构建环境策略管理；
  Enterprise 默认使用本地/受控模型；
  外部模型只允许用于明确批准的非敏感代码/IP 场景；
  DSH 不持有生产密钥或生产数据。
```

---

## 5. Agent 身份与委派

Agent 不能借用人类账号，也不能拿到长期通用 token。

```text
delegated_agent_id
owner_user_id
tenant_id
workspace_id
task_id / run_id
capabilities
sandbox_id
expires_at
approval_ref
```

生命周期：

```text
human requester
  -> 创建 task / delegation
  -> 下发受限 capability
  -> agent 在沙箱运行
  -> 提交 patch / derivation / test / trace
  -> 身份和权限到期
```

必须满足：

```text
最小作用域
自动过期
可撤销
不能跨租户
不能读取人类 session 的敏感上下文
不能绕过 human approval
失败 / 越权 / 越界操作留审计
```

Agent 只能提交候选结果，不能自己批准任务、工具、运行或报告。

---

## 6. 新工具接入闭环

```text
工具文档
  -> ToolInspector
  -> ToolContractDraft
  -> 人工审阅 ToolContract
  -> approved / frozen ToolContract
  -> CodeWorkspace（base snapshot）
  -> DSH / 工具接入者写候选代码、测试、SBOM
  -> CodeDerivation
  -> 人工代码审阅 + tool owner / security 审阅（按需）
  -> ToolRelease draft
  -> 人工批准 ToolRelease
  -> validation / promotion
  -> run
```

每一步不能跳：

```text
契约未批准 -> 不能进入正式代码发布
代码未审阅 -> 不能创建已批准 ToolRelease
ToolRelease 未批准 -> 不能进入 run
validation 未批准 -> 不能进入 L3
```

### 6.1 工具接入者的最小职责

```text
读工具文档
写工具适配代码
写测试
生成 SBOM / license
提交 derivation
回应审阅意见
```

不能：

```text
自己批准 ToolContract
自己批准 ToolRelease
自己批准 validation
自己部署到生产
自己修改平台 auth / audit / tenancy
```

---

## 7. 平台开发与发布分离

### 7.1 平台开发者

```text
在自己的分支写代码
运行测试 / 静态检查
提交 PR
请求 code owner 审阅
```

不能：

```text
直接 push main / prod
自己 merge 自己的生产变更
读取生产密钥
关闭审计
直接连生产 DB 写数据
```

### 7.2 平台维护者 / 运维

```text
在批准后执行部署
执行批准的 migration / config / restore
处理部署失败 / 回滚
查看运维指标和必要日志
```

不能：

```text
自己批准代码 / 研究方案 / ToolRelease
删除审计记录
绕过发布流水线
无审计使用 break-glass
```

### 7.3 发布链

```text
PR
  -> CI / 架构校验 / 迁移锁 / 测试
  -> code review
  -> human merge approval
  -> release candidate
  -> staging / 灰度（如需要）
  -> production deploy approval
  -> deploy
  -> post-deploy verification
```

生产部署必须记录：

```text
commit / image digest
approver
deployer
environment
before / after version
rollback plan
```

---

## 8. 数据、密钥和审计的禁止边界

```text
不能把原始患者数据作为开发测试数据
不能用生产数据调试 Agent
不能把生产密钥放进 Agent 环境
不能让 Agent 写 audit 表 / 审计链
不能给 Agent 审计管理员权限
不能让平台开发者同时拥有审计私钥和审计删除权限
```

涉及生产排障时：

```text
只读 / 最小范围 / 限时 / 双人 / 有审计
break-glass 账号独立、不可长期持有、事后复核
不能以“排障”为理由给 Agent 全量生产权限
```

---

## 9. 第三方工具开发者

外部工具开发者必须被当成外部主体：

```text
NDA / DUA / 责任约定
只访问隔离的 code workspace
不接触生产、医院数据或其他租户
代码、测试、SBOM、license 全部提交
由内部审阅者审计
不能直接发布 ToolRelease
不能使用平台内部凭证
```

第三方代码也遵循：

```text
candidate patch -> review -> ToolRelease -> validation -> promotion
```

---

## 10. 审计事件

```text
agent_identity.issued / expired / revoked
sandbox.started / stopped
code_workspace.created
code_file.write
code_command.exec
patch.created
code_derivation.created
tool_contract.approved
tool_release.approved
validation.approved
platform.pr.created / merged
platform.deploy.approved / deployed / rolled_back
secret.accessed / rotated
audit.read / audit.export
```

每条记录：

```text
actor / agent_id / owner
tenant / workspace
task / run
capability used
files / paths / command / patch hash
before_hash / after_hash
approval_ref
timestamp
```

不记录 secret 明文；只记录 secret id、访问范围、操作类型。

---

## 11. 当前状态

### 11.1 已有基础

```text
CodeWorkspace / CodeDerivation
ToolContract / ToolRelease
ToolInspector
CodeWorkspace / ToolRelease API
validation / promotion
human approval endpoints
audit / incident / repair
```

### 11.2 尚未完成

```text
DSH 的 code workspace 级 capability isolation
Agent identity / delegated identity
临时 credential
sandbox / path allowlist
platform developer / tool integrator / reviewer 完整 RBAC
code owner / tool owner 分离
ToolRelease 自审禁止的强制实现
生产部署 / migration / secret 的权限分离
第三方工具开发者接入控制
审计事件的完整覆盖
```

当前不能声称：

```text
DSH 已经没有全量开发权限
所有代码写入经过隔离
工具接入者不能自批
平台开发者不能自部署
```

---

## 12. 分阶段推进

### Phase 0：能力模型和职责分离

```text
列角色、capability、环境、审批链
定义作者 / 审阅 / 批准 / 发布 / 审计的权力矩阵
```

### Phase 1：代码工作区隔离

```text
CodeWorkspace / base snapshot
Agent identity
path allowlist
no secrets / no production mounts
```

### Phase 2：工具接入闭环

```text
ToolContract -> derivation -> review -> ToolRelease
自审禁止
SBOM / license / tests
```

### Phase 3：平台发布权限分离

```text
branch / PR / CI / review / staging / prod deploy
maintainer / developer / code owner
migration / config / rollback 审计
```

### Phase 4：第三方工具开发者和外部审计

```text
外部开发者隔离
第三方工具代码审阅
外部审计只读验证
```

---

## 13. 入职后需要确认的问题

```text
1. 谁有平台生产代码写权限、谁有发布权？
2. 工具接入者是否允许使用 DSH？在哪个环境？
3. DSH 是否能访问平台仓库，还是独立的 code workspace？
4. 谁批准 ToolContract / ToolRelease / validation？
5. 谁负责部署、migration、密钥、备份？
6. 开发测试是否允许用真实数据？在什么条件下？
7. 外部工具开发者的合同、NDA、代码审阅和访问范围？
8. Agent identity 和 credential 由谁签发、多久过期？
9. code workspace 的禁止路径和命令白名单？
10. 生产 break-glass 如何双人控制和事后审计？
```

---

## 14. 设计验收标准

```text
DSH 没有个人 session 和长期生产凭证
DSH 不能写生产目录 / audit / auth / tenancy / migrations
DSH 产出是 patch / derivation，不是生产事实
工具接入者不能审批自己的 ToolContract / ToolRelease
代码作者不能自审
平台开发者不能自部署
运维不能改研究方案
审计员只读
外部工具开发者不能接触生产数据
所有代码、命令、patch、审批、部署有审计
DSH 审计只记录 code task / patch / tests / CI / approval / release；
DSH 内部 trace 不是 runtime audit fact
DSH 可创建候选 branch / PR，但不能 merge / deploy
DSH 测试和网络受 sandbox allowlist 限制，不能访问医院数据
CodeDerivation / release candidate 按 base snapshot + patch hash + test/CI 去重
DSH 不接触患者数据；Enterprise 默认本地/受控模型
AI 只提供辅助分析，最终结论由 human 裁决
execution / validation / review / human decision / approval 状态分离
Agent 不能自批、自签、不能宣布科学有效性
Personal self-approval 有明确标记；Enterprise 有 maker-checker
人类裁决记录 actor / role / decision / reason / evidence / time
```

---

## 15. 一句话总结

```text
08 不是限制 Agent 写代码，
而是定义：候选代码如何在不具备生产权限的前提下，
经过审阅、契约、验证和发布门禁，才能成为可执行事实。
```

这也是“开发者权限”和“Agent 构建能力”之间必须存在的隔离层。

---

## 16. 个人版 / 企业版双形态与仓库拆分计划

### 16.1 结论：运行时和构建时分开，两个产品形态并行

Personal 版的可搬迁、插件模型配置、审计链和 baseline 打磨计划见：
[Personal Edition 打磨计划表](../2026-12-17-personal-edition-baseline-plan.md)。

SciPal 的运行时核心不依赖 DSH。DSH 是维护者侧的编码能力，用来让平台可以持续修改、接入新工具和修巡检器；它不是医生、领导、生信执行、实验室、平台运营或运行时 Agent 的使用入口。

因此保留两条产品线，并明确按两个仓库独立开发：

```text
Personal / Solo
  当前 sci-pal 仓库
  面向超级个体、独立研究者、生信/算法开发者
  一个人可以拥有多个角色，DSH 作为本地/个人开发工具

Enterprise / Institution
  新仓库 scipal-enterprise（名称待确认）
  面向医院、研究单位、平台团队
  角色分离、服务端授权、maker-checker、DSH 仅维护者使用
```

这不是把个人版阉割成企业版，也不是把企业版权限强塞进个人版。两条产品线从同一 baseline 出发，但不追求“同一个仓库/同一套代码同时支持两个模式”；企业版独立改造，个人版继续保持简单。

### 16.2 两种形态的边界

| 维度 | Personal / Solo | Enterprise / Institution |
|---|---|---|
| 目标用户 | 超级个体、生信/算法开发者、独立研究者 | 医院、PI/领导、生信执行、实验室、平台运营、维护者、审计 |
| 身份 | 本地账号 / 单用户 | 组织身份、SSO/OIDC、团队、workspace、租户 |
| 角色 | 一个人可显式持有多个角色 | 角色必须分离并服务端授权 |
| 代码演进 | 可使用 DSH 作为本地开发工具 | DSH 只给维护者，属于独立构建平面 |
| 运行时 DSH | 不需要；DSH 不可用不影响业务 | 明确禁止运行时依赖 DSH |
| 审批 | 本地研究/开发允许单人多角色，必须记录为 solo/self-approval | 作者、审阅者、批准者、发布者分离；关键变更 maker-checker |
| 数据 | 公开数据/非临床研究数据优先 | 按数据授权、租户、审计和医院边界管理 |
| 运行环境 | 本机/单机/小团队 | 高可用、备份、监控、值班、升级和回退 |
| 发布 | 个人发布可简化，但不能由 Agent 自批 | 独立发布审批、变更记录、回滚和审计 |

### 16.3 角色与权限原则

```text
平台维护者/开发者使用 DSH；
生信执行人员不使用 DSH；
生信领域能力不等于工程维护权限；
医生、领导、实验室、平台运营不需要 DSH；
运行时 Agent 不是维护者，也不是 DSH。
```

个人模式允许一个人拥有多种角色，但应显式标记；企业模式不允许默认超级用户。

建议企业版至少区分：

```text
医生 / 临床用户
研究方案作者 / PI
研究方案审阅/批准者
生信执行人员
实验室人员
平台运营
生信工具维护者
平台开发者/维护者
发布审批人
审计员
运行时 Agent / 服务身份
```

### 16.4 仓库拆分策略

先 fork / 保留 Git 历史创建企业版仓库，不要手工复制文件；创建后两条产品线独立开发：

```text
当前仓库：
  sci-pal / dev
    -> Personal / Solo 主线
    -> 保留 DSH 个人编码体验
    -> 保留单人多角色能力

新仓库：
  scipal-enterprise / dev
    -> 企业版主线
    -> 增加 SSO、服务端 RBAC、发布审批、租户/审计、运维包装
    -> 不把 DSH 作为运行时依赖
```

以下是两条独立仓库的产品关系，不是自动同步的 monorepo 关系：

```text
Personal / Solo       Enterprise / Institution
  当前 sci-pal 仓库      fork 后的 scipal-enterprise 仓库
  独立开发               独立开发
  独立发布               独立发布
  单人多角色 / DSH 本地   角色分离 / DSH 仅维护者
```

原则：

```text
1. 不做 personal_mode / enterprise_mode 双模式开关，不在一个仓库里维护两套权限分支。
2. 企业专属模块：SSO、服务端 RBAC、发布审批、租户/审计、运维包装只留在 Enterprise。
3. Personal 只保留超级个体需要的简单路径；不引入企业角色分支来“兼容”企业版。
4. 两个仓库独立发布和独立测试；不自动 upstream merge，也不要求同 commit 同步。
5. 只有安全修复 / 关键 bugfix，经过评估后通过 PR 按需 cherry-pick / backport 到另一仓库。
6. 共享的是设计原则、安全边界和接口协议，不是强制共享同一套运行时代码。
7. 不复制 untracked artifacts、数据、密钥、.env 和数据库。
8. 初期不强行抽公共 core 包；后续只有重复成本明确时才考虑，不作为双模式前提。
```

### 16.5 计划表

| ID | 阶段 | 交付物 | 所在仓库 | 验收标准 | 状态 |
|---|---|---|---|---|---|
| E0.1 | 仓库基线 | 在 Personal 打 baseline tag，确认 dev 可构建 | Personal | tag 可复现；不复制未跟踪产物 | PENDING |
| E0.2 | 企业版仓库 | fork 当前仓库，保留 Git 历史，配置 upstream 作为回移参考 | Enterprise | 可从 baseline 构建；历史可追溯 | PENDING |
| E0.3 | 独立开发规则 | 两个仓库独立分支/发布、安全修复 cherry-pick/backport 流程、CODEOWNERS | 双仓库 | 无自动 upstream 同步；无双模式分支；安全修复可追踪回移 | PENDING |
| E0.4 | 双版本文档 | README、部署、差异、DSH/运行时边界说明 | 双仓库 | 新读者能区分 Solo 与 Institution | PENDING |
| E1.1 | 角色/能力模型 | persona、role、capability、scope 矩阵 | Enterprise | 企业角色和权限有服务端定义 | PENDING |
| E1.2 | Personal 策略 | 显式多角色、solo 自批边界、DSH 使用说明 | Personal | 个人版默认体验不变；自批有标记和审计 | PENDING |
| E1.3 | Enterprise 策略 | 角色分离、SSO、团队/租户、break-glass | Enterprise | 无默认超级用户；权限可回收 | PENDING |
| E2.1 | 运行时隔离 | runtime no-DSH 依赖检查和启动/运行验证 | 双仓库 | DSH 不在时，登录、运行、审批、报告仍可用 | PENDING |
| E2.2 | DSH 构建平面 | 维护者独立控制台/入口；Code Workspace 隔离 | Enterprise | 非维护者看不到/调不到 Code Workbench | PENDING |
| E2.3 | 运行时代码入口门禁 | /bio/code、contract/release 写路由的角色门禁 | Enterprise | 医生/PI/生信执行/运营无维护者权限 | PENDING |
| E3.1 | 审批分离 | 作者、审阅者、批准者、发布者 maker-checker | Enterprise | 关键变更作者不能自批；Agent 永远不能自批 | PENDING |
| E3.2 | 数据与密钥边界 | DSH 不持有生产数据/密钥；最小权限构建环境 | Enterprise | DSH 仅拿代码/测试环境/脱敏数据 | PENDING |
| E4.1 | 平台运营 | 部署、监控、备份、回滚、值班、审计导出 | Enterprise | 运维与业务审批职责分离 | PENDING |
| E4.2 | 测试矩阵 | Personal 回归 + Enterprise 权限 + 无 DSH 运行 | 双仓库 | 两套测试均通过；权限用例覆盖 | PENDING |
| E5.1 | 试点 | 一个医院/单位的角色分离试点 | Enterprise | 通过角色/审批/审计验收，不靠演示账号 | PENDING |
| E5.2 | 版本管理 | 双版本发布节奏、兼容矩阵、升级和回退 | 双仓库 | Personal 不被企业化拖慢；Enterprise 可独立发布 | PENDING |

### 16.6 Personal 模式不能丢失的东西

```text
个人版仍然保留：
  一个人类 owner 使用完整工作流
  本地 DSH 编码体验
  CodeWorkspace / patch / tests
  快速接入新工具
  本地研究、公开数据和单机运行
```

个人版的“多角色”应显式授权，并记录为：

```text
solo_owner / multi_role
local_research_use
solo_self_approval（如果用于本地研究/非临床）
```

个人版不能用于：

```text
跳过 Agent 不能自批的红线
把 raw hospital data 交给 DSH
把未审阅的候选代码直接当作生产 release
声称临床或生产验收
```

### 16.7 Enterprise 模式的硬约束

```text
1. 运行时不需要 DSH；DSH 不可用，业务继续运行。
2. DSH 只在维护者构建平面；不是医生/领导/生信执行/运营入口。
3. 服务端校验角色 + capability + workspace scope，不靠隐藏导航。
4. 代码作者不能默认批准自己的 Contract / Release。
5. Agent 不能自批，也不能成为维护者。
6. 生产凭据、医院数据、审计密钥不进入 DSH/Code Workspace。
7. 企业仓库从 Personal baseline fork 后独立开发；企业专属改动留在 Enterprise。
8. 不做一个仓库同时承载 personal_mode / enterprise_mode 的权限分支；两条产品线独立演进。
9. AI 只提供辅助分析，最终结论由 human 裁决；execution / validation / review / human decision / approval 分离。
10. 原始敏感数据不进入模型；样品/分组名为 keyed pseudonym；模型调用经 Model Gateway。
```

### 16.8 非目标

```text
不是删除个人版；
不是把个人版和企业版做成两套毫无关系的产品（共享设计/协议，代码按仓库独立开发）；
不是在一个仓库里同时维护 personal_mode / enterprise_mode 两套权限分支；
不是让 Personal 和企业版保持自动 upstream 同步；
不是让企业用户使用 DSH；
不是让 DSH 成为运行时依赖；
不是现在就把所有模块拆成微服务；
不是用一套“超级管理员”绕过权限设计。
```

---

## 17. 相关设计
- [06 研究执行基础设施与平台自审计设计](06-research-execution-infrastructure-and-platform-audit-design.md)
- [07 平台多租户、信任边界与第三方审计设计](07-platform-tenancy-trust-and-third-party-audit-design.md)
