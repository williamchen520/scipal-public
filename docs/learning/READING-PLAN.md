# 推荐阅读计划表

> 面向：从生信分析师转工程负责人，已能构建 SciPal，但工程约束仍需补强。
> 原则：少读、配演练、每本书产出一个可检查的 artifact。
> 节奏：每周 4 小时阅读 + 4 小时动手，约 28 周。

## 0. 先读结论

```text
第一阶段只读 4 本：
  The Pragmatic Programmer
  A Philosophy of Software Design
  Software Engineering at Google
  The Turing Way

不要先读：
  Clean Code（容易学成形式主义）
  代码大全（太厚，当前收益慢）
  纯算法书（不是当前瓶颈）
```

## 1. 总表

| 阶段 | 周 | 书 / 资源 | 重点 | 为什么现在读 | 产出 |
|---|---|---|---|---|---|
| P0 工程习惯 | 1–2 | The Pragmatic Programmer | DRY、正交性、 tracer bullet、自动化 | 先把“能跑”变成“可维护” | 一次小重构 + 复盘 |
| P0 Git | 1–2 | Pro Git（免费） | 2/3/6/7/10 章：分支、合并、rebase、reflog | 你已经踩过 gitee 分叉 | 画一次 merge/rebase 图 |
| P0 工具 | 1–2 | MIT Missing Semester（免费） | shell、git、调试、profiling | 补命令行基本功 | 一次故障排查记录 |
| P1 设计 | 3–6 | A Philosophy of Software Design | 复杂度、深模块、接口 | 你正在拆子系统边界 | 一页 ADR：为什么这样分层 |
| P1 测试 | 3–6 | Software Engineering at Google（免费） | 测试、评审、弃用、CI | 你踩过本地绿 CI 红 | 给 agent_tasks 加集成测试 |
| P1 可复现 | 3–6 | The Turing Way（免费） | 可复现、数据版本、环境 | 科研 RAG 的底线 | 一份 reproducibility checklist |
| P2 数据库 | 7–10 | PostgreSQL: Up and Running | 事务、索引、角色、备份 | 你踩过 DDL 权限和迁移 | 一次 backup→restore 演练 |
| P2 SQL | 7–10 | SQL Performance Explained | 索引、执行计划 | 检索会越来越依赖 SQL | 给 3 条慢查询做 explain |
| P2 数据系统 | 7–10 | DDIA 第 1–4 章 | 可靠性、可扩展、存储、编码 | 为任务队列/证据链打底 | 画一张数据流图 |
| P3 稳定性 | 11–14 | Release It! | 超时、熔断、舱壁、重试 | worker/任务系统直接相关 | 给 worker 加超时/退避演练 |
| P3 数据系统 | 11–14 | DDIA 第 5–9、11 章 | 复制、分区、事务、流处理 | 未来多 worker/多租户 | 一页 failure mode 表 |
| P4 部署 | 15–18 | Docker Deep Dive | 镜像、容器、网络、卷 | 你踩过镜像旧、容器 405 | 复现一次 image vs source 故障 |
| P4 DevOps | 15–18 | The DevOps Handbook（选读） | 流水线、反馈、持续交付 | 把手工发布变成流程 | 一张部署检查表 |
| P5 安全 | 19–22 | Threat Modeling: Designing for Security | 信任边界、STRIDE、缓解 | sandbox/多租户前必读 | 一份 SciPal threat model |
| P5 可观测 | 19–22 | Observability Engineering | 日志、指标、trace、SLO | 任务失败要能重建 | 一次 task trace 复盘 |
| P5 科研 | 19–22 | Research Software Engineering with Python（免费） | 测试、打包、复现 | 把科研习惯工程化 | 一份环境锁定说明 |
| P6 AI 系统 | 23–26 | AI Engineering（Chip Huyen） | RAG、评测、agent、成本 | 你正在做 AI 平台 | 一页 eval 计划 |
| P6 架构 | 23–26 | Staff Engineer（Will Larson） | 技术判断、决策、影响力 | 从写代码到定边界 | 一份技术决策记录 |
| P7 参考 | 随时 | The Missing README | 工程实践速查 | 遇到具体问题查 | 团队 checklist |
| P7 参考 | 随时 | Working Effectively with Legacy Code | 安全改老代码 | 改旧模块时读 | 一次 seams 练习 |

## 2. 分阶段阅读说明

### Phase 0：工程习惯（第 1–2 周）

目标：

```text
不再把“能跑”当完成
知道 commit / branch / merge / revert 的真实行为
会用命令行定位问题
```

读：

```text
The Pragmatic Programmer（全本，重点 DRY / 正交性 / 自动化）
Pro Git 第 2、3、6、7、10 章
MIT Missing Semester（shell / git / debugging）
```

演练：

```text
1. 在测试仓库制造一次分叉，用 merge 和 rebase 各解一次
2. 用 reflog 找回一个“丢失”的 commit
3. 写一页《我为什么会把本地绿当成 CI 绿》
```

### Phase 1：设计与测试（第 3–6 周）

目标：

```text
能判断模块边界是否合理
能写出有意义的测试，而不是只测 happy path
```

读：

```text
A Philosophy of Software Design（全本，很短）
Software Engineering at Google（测试 / 评审 / CI / 弃用章节）
The Turing Way（可复现章节）
```

演练：

```text
1. 写一页 ADR：为什么 agent_tasks 与 claims 分开
2. 给 agent_tasks 加一个真实集成测试
3. 写一份 reproducibility checklist
```

### Phase 2：数据库与数据系统（第 7–10 周）

目标：

```text
能自己设计 migration、索引、权限和备份
理解任务系统的持久化边界
```

读：

```text
PostgreSQL: Up and Running（1–6 章 + 备份）
SQL Performance Explained（全本）
DDIA 第 1–4 章
```

演练：

```text
1. 做一次 backup -> restore -> 校验
2. 对一个慢查询做 EXPLAIN，并加索引验证
3. 画一张 SciPal 数据流图：paper -> sentence -> evidence -> claim
```

### Phase 3：稳定性与失败模式（第 11–14 周）

目标：

```text
能预判 worker / 队列 / 外部依赖的失败
知道 at-least-once、幂等、lease、重试的代价
```

读：

```text
Release It!（全本，重点稳定性模式）
DDIA 第 5–9、11 章
```

演练：

```text
1. 给 worker 加超时、退避、dead-letter 的演练
2. 写一页 failure mode 表：卡住 / 重复 / 部分成功 / 超时
3. 做一次“杀 worker”恢复测试
```

### Phase 4：部署与配置（第 15–18 周）

目标：

```text
分得清镜像、容器、挂载、配置、secret
能复现“本地对、容器错”的问题
```

读：

```text
Docker Deep Dive（1–8 章）
The DevOps Handbook（选读）
```

演练：

```text
1. 复现一次 image 旧 / source 新的故障
2. 写一份部署检查表：build / env / health / rollback
3. 做一次 secrets 不落盘的检查
```

### Phase 5：安全、可观测、科研（第 19–22 周）

目标：

```text
能对 sandbox / token / 多租户做威胁建模
任务失败能靠日志重建
科研结论能复现
```

读：

```text
Threat Modeling: Designing for Security
Observability Engineering
Research Software Engineering with Python
```

演练：

```text
1. 写一份 SciPal threat model：资产 / 信任边界 / 攻击面
2. 给 task 加 correlation id，做一次 trace 复盘
3. 写一份环境锁定说明：模型、数据、代码、参数
```

### Phase 6：AI 系统与架构判断（第 23–26 周）

目标：

```text
能设计 RAG 评测，不被指标假象骗
能从“写代码”转向“定边界、做取舍”
```

读：

```text
AI Engineering（Chip Huyen）
Staff Engineer（Will Larson）
```

演练：

```text
1. 写一页 eval 计划：数据集、指标、污染控制、拒绝策略
2. 写一份技术决策记录：为什么现在不做 S7/S8
3. 做一次架构复盘：哪些边界是硬的，哪些是临时的
```

## 3. 每周节奏

```text
周一    30 分钟：读一章，写 5 条要点
周三    60 分钟：动手演练
周五    60 分钟：把演练写成文档/测试
周日    30 分钟：复盘：这周哪个判断错了
```

最低标准：

```text
每读完一本，必须留下一个 artifact：
  ADR / 测试 / 检查表 / 复盘 / threat model
否则不算读完。
```

## 4. 你的特殊情况

优势：

```text
实验设计
数据质量
对照与混杂因素
可复现意识
```

要补：

```text
把“实验记录”变成 ADR / migration / test / audit
把“我觉得”变成“可检查的门禁”
```

不要做：

```text
不要试图补成 CS 科班
不要同时读 5 本书
不要只读不写
不要用读书替代演练
```

## 5. 读完的判定

不是“翻完”，而是能回答：

```text
1. 这个设计在什么条件下会失败？
2. 这个失败如何被发现？
3. 如何回滚？
4. 如何证明结果可复现？
```

能回答这四个问题，才算真正补上。
