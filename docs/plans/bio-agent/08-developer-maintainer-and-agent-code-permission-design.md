# 开发者、维护者与 Agent 代码能力——权限边界详细设计方案

> 日期：2026-12-15  
> 状态：design_only / 未实现 / 尚未完成平台级细粒度 RBAC、Agent 身份和代码沙箱隔离  
> 文档编号：08  
> 定位：平台开发、工具接入、DSH/Code Agent 代码能力、维护运维和审批权的边界。  
> 依赖：入职后与重通院、医院信息中心、平台运维、安全、法务和工具维护方共同确认；当前阶段只做设计。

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

---

## 4. DSH / Code Agent 的能力边界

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

## 16. 相关设计

- [06 研究执行基础设施与平台自审计设计](06-research-execution-infrastructure-and-platform-audit-design.md)
- [07 平台多租户、信任边界与第三方审计设计](07-platform-tenancy-trust-and-third-party-audit-design.md)
