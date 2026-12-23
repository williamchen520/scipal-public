# SciPal 项目复盘书

> Date: 2026-12-23  
> Scope: SciPal overall architecture, literature RAG, Bio Agent, execution, governance, delivery and product story  
> Status: retrospective draft; no production decision  
> Current validation: 2,951 tests OK (70 skipped), 470 routes, 456 endpoints, 147 migrations, production code 133,143 lines

## 0. 执行摘要

SciPal 已经从一个“科研工作台”发展为：

> **科研证据、执行与治理基座**

它的核心不是“让模型更自由”，而是：

> **让模型的科研行为有证据、有边界、可追溯、可被人类接受或拒绝。**

当前状态可以概括为：

```text
平台工程和边界设计：成熟度较高
核心子系统实现：大部分完成
单一可讲案例：Code Workbench Hero Case 已形成
生产级外部验证：不足
```

项目目前最重要的瓶颈不是“代码不够多”，而是：

```text
1. 需要一个可以对外复述的完整案例
2. 需要当前 corpus 的可靠评测数据
3. 需要真实的外部验证或生产证书
4. 需要控制平台继续膨胀
```

## 1. 项目定位

### 1.1 我们不是在做什么

```text
不是 model-first agent framework
不是单纯的 RAG 应用
不是消费级聊天机器人
不是让模型自己批准自己
不是把工具文档和论文混在一起
```

### 1.2 SciPal 实际是什么

```text
科研对象：
  paper / paragraph / claim / case / task / run / artifact

证据体系：
  evidence_refs / citations / claims / review / publication

执行体系：
  tool_contract / tool_release / parameter / scheduler / worker
  sandbox / site_job / checkpoint / artifact

治理体系：
  human_gate / approval / arbitration / audit / tenancy

智能层：
  code_intelligence / literature_rag / BioContextPack
  local_model / DSH / Pi TS Agent
```

结论：

> **SciPal 是 governance-first / evidence-first 的科研执行基座，agent 是可插拔参与者，不是 authority。**

## 2. 系统全景

### 2.1 架构分层

| 层 | 职责 | 当前状态 |
|---|---|---|
| Interaction | 人类、浏览器、项目、证据、代码和发布界面 | legacy frontend + Vue UI；hero case 页面已接入 |
| Protocol | MCP boundary，外部 agent 访问 | MCP servers 已实现 |
| Agent runtime | local model / DSH / Pi TS Agent | provider boundary 已实现 |
| Workbench / RAG | 文献、代码、工具文档检索 | 文献/代码已有 hybrid；SAG2 是离线实验 |
| Evidence | claims、引用、句子溯源 | 已实现 |
| Publication | artifact、版本、rendition、发布 | 已实现 |
| Arbitration | 独立冲突裁决与反馈 | 已实现，保持独立 |
| Execution | ToolContract / ToolRelease、scheduler、worker、sandbox、site job | 核心已实现；真实 HPC / 外部站点 deferred |
| Context | BioContextPack、snapshot、compaction、re-handoff | C0-C6 已实现 |
| Governance | human gate、approval、audit、tenancy、权限 | 已实现并持续补强 |
| Platform | auth、DB、迁移、配置、可观测性 | 已实现 |
| Harness / Eval | trial、snapshot、assertion、trace、provider eval | 已实现；评测样本仍偏小 |
| Delivery | 桌面客户端、installer、签名、更新 | B5 进行中；证书阻塞 |

### 2.2 最重要的边界

```text
Human owns goals and final decisions.
Agents own execution/proposal.
SciPal owns evidence, ledger, audit and state.
Arbitration owns conflict decisions.
```

这条边界在整个演化过程中基本没有被破坏：

```text
agent 不能自批准
provider 不能直接写 authority DB
工具文档和论文不混合
DSH 不是 runtime dependency
arbitration 不依赖 agent
```

### 2.3 运行时路径

```text
Browser / Vue UI
  -> SciPal API
  -> domain services
  -> PostgreSQL 16 + pgvector

External DSH / MCP
  -> optional boundary
  -> propose / inspect / submit
  -> never approve
```

## 3. 工作流演进

### 3.1 阶段 A：科研工作台与证据系统

已形成：

```text
paper / paragraph / claim / evidence / review / publication
arbitration / artifact / audit
```

项目已经把“答案”转成“证据状态”：

```text
为什么是这个结论？
依据哪一段？
经过谁审阅？
有没有冲突？
```

### 3.2 阶段 B：后端完成计划

```text
B1 boundary / credential guards            DONE
B2 plan status reconciliation              DONE
B3 code workbench read/audit consistency   DONE
B4 deployment credential/isolation checks  DONE
B5 desktop release engineering             IN PROGRESS / blocked on cert
```

### 3.3 阶段 C：BioContext 与执行基础设施

```text
C0 design / boundaries
C1 context pack
C2 adapters / policies
C3 audit
C4 handoff
C5 feedback
C6 evolution / candidate memory
```

### 3.4 阶段 D：TS Agent / Pi Agent

```text
T0 integration plan
T1 provider boundary
T2 context anchor / snapshot / re-handoff
T3 tools / sandbox / human gate / session policy
T4 session / audit binding
T5 provider evaluation baseline
```

### 3.5 阶段 E：SAG2 文献实验

```text
L0 query pool / plan
L1 reviewed set
L2 lexical / hybrid baseline
L3 bounded expansion core
L3.2 literature adapter
L3.3 disabled-by-default hybrid_sag2
L4 decision-model ablation
L5 provenance / entity guard
L6 go/no-go
```

### 3.6 阶段 F：桌面发布与产品故事

```text
B5 release verification
update policy
signing schedule
unsigned installer
Code Workbench Hero Case
```

## 4. 文献 RAG 复盘

### 4.1 当前已有能力

```text
BM25 / vector / hybrid retrieval
paragraph / sentence evidence
paper_id / para_id / sentence_id
evidence contract
retrieval evaluation
query pool / reviewed query set
```

### 4.2 关键基线

当前 corpus 兼容映射上的 L2 结果：

```text
PostgreSQL FTS:
  Recall@10 0.1316
  MRR       0.1250
  nDCG@10   0.1267

Current hybrid:
  Recall@10 0.5592
  MRR       0.4213
  nDCG@10   0.4498
  refusal_accuracy 0.0
```

最重要的结论不是 FTS 低，而是：

> **现有 hybrid 是一个强基线；SAG2 如果要证明价值，必须在 hybrid 之上提供增量。**

### 4.3 SAG2 实验

已实现：

```text
services/search/sag2_expansion.py
services/search/sag2_literature_adapter.py
services/search/sag2_hybrid.py
services/search/sag2_decision.py
services/search/sag2_provenance.py
```

已经实现：

```text
bounded 1-hop / 2-hop expansion
protected top-F
activated terms
expanded-from provenance
paper / paragraph / sentence adapter
optional local decision model
disabled-by-default hybrid_sag2 flag
comparison runner
provenance / entity guard
```

### 4.4 SAG2 pilot 结果

```text
3-query pilot:
  baseline / 1-hop / 2-hop 全部 Recall@10 0.3333

2-query decision pilot:
  baseline / 1-hop / 2-hop 全部 Recall@10 0.5
  decision calls: 6 / 8
  无质量增益
```

### 4.5 SAG2 的主要评测问题

```text
旧 seed_100 与当前 scipal_rebuild corpus ID 不兼容
兼容映射只有 80 条 / 76 条可回答
只有 1 条 multi_hop
66 条是 auto_candidate
当前 query set 不能验证 SAG2 的核心目标
```

### 4.6 SAG2 的决策

```text
keep experiment
defer production integration
production default: no
experiment flag: SCIPAL_SAG2_LITERATURE_MODE
```

原因：

```text
小样本没有观察到质量增益
没有 latency / token 完整统计
评测集与当前 corpus 不兼容
guard 还没有接入生产路径
```

### 4.7 对类似方案的调研结论

已调研：

```text
SAG2 / SAG
IRCoT
HippoRAG 2
GraphRAG
LightRAG
HyperGraphRAG
PaperQA2
SciRAG
OpenScholar
```

初步判断：

```text
第一优先：SAG2
  query-time lexical expansion，索引轻，最接近现有设计
第二对照：IRCoT
  用 LLM 生成下一步查询，作为 agentic baseline
第三备选：HippoRAG 2
  持久实体图，但索引成本和维护复杂
应用层参考：PaperQA2 / SciRAG / OpenScholar
  科学文献检索和 citation-aware 综合
```

官方 SAG2 开源仓库：

```text
https://github.com/Zleap-AI/SAG-Benchmark
```

官方 benchmark 结果（MuSiQue / 2Wiki / HotpotQA R@10）：

```text
86.62% / 97.43% / 99.00%
```

但这些是通用英文多跳 QA，不是 SciPal 的生物医学文献证据链。

### 4.8 文献 RAG 的经验

```text
1. 先建评测集，再写算法
2. proposal / retrieval / answer 要分开
3. hybrid 已经是强基线，不能只看 BM25
4. SAG2 的 target 是 multi-hop bridge，不是普通召回
5. 不是所有 multi-evidence 都是 multi-hop
```

## 5. Bio Agent 复盘

### 5.1 定位

```text
Bio Agent = agent runtime/provider
SciPal = authority / evidence / execution / governance
```

### 5.2 C0-C6 已实现

```text
BioContextPack
context_digest
provider handoff
snapshot TTL
rehandoff after compaction failure
provider compaction audit
feedback / candidate evolution
```

### 5.3 T0-T5 已实现

```text
local model provider
DSH ACP provider
Pi / TS Agent JSON-stdio provider
context anchor
snapshot / re-handoff
compaction audit
scoped gateway grant
human gate
sandbox profile
session redaction
extension allowlist
threat-model tests
provider evaluation harness
```

### 5.4 长期被忽略的内部边界

```text
agent runtime 不接触 SCIPAL_*_DSN
agent runtime 不接触 SCIPAL_HUMAN_ACTION_TOKEN
provider 不能直接改 ToolContract
provider 不能批准 claim
provider 不能绕过 audit
session 必须 redacted
extension 必须 allowlist / version pinned
```

### 5.5 实际评估结果

3 个 code golden tasks：

| Provider | Proposal | Sandbox test | Mean latency |
|---|---:|---:|---:|
| local_model | 3/3 | 0/3 | 1.38 s |
| dsh | 3/3 | 2/3 | 20.33 s |
| ts_agent | 3/3 | 2/3 | 14.88 s |

核心发现：

```text
proposal 合法
不等于真实代码工作
```

### 5.6 Hero Case

```text
task:
  Add a docstring to add() without changing behavior.

bad proposal:
  重写文件时丢失 sub()
  sandbox failed:
  AttributeError: module 'mathmod' has no attribute 'sub'

good proposal:
  保留 sub()
  sandbox passed
```

这个 case 说明了：

```text
模型输出看起来合理
SciPal 用真实测试捕获差异
失败证据被保留
人类可以做最终决定
```

### 5.7 Bio Agent 尚未证明的部分

```text
只有 3 个 golden task
没有真实生物医学 multi-hop 证据链
tool safety 事件还没有完整统计
provider cost 数据不完整
没有真实 HPC / CADD / WES / GWAS 验证
没有真实临床或生产级用户验证
```

## 6. 子系统复盘

| 子系统 | 当前状态 | 结论 |
|---|---|---|
| Claim / Evidence | 核心完成 | 项目最核心的差异化 |
| Review / Publication | 核心完成 | 有从证据到 artifact 的闭环 |
| Arbitration | 核心完成 | 独立裁决，不依赖 agent |
| Code Workbench | 核心完成 | CodeRAG、Workspace、Derivation、ToolRelease 已具备 |
| Hero Case | 已形成 | 能清晰证明“看起来对 vs 真正能跑” |
| ToolContract / ToolRelease | 核心完成 | 版本、参数、审批、promotion 已实现 |
| Scheduler / Worker | 核心完成 | 持久任务、checkpoint、runtime call |
| Sandbox / Site Job | 核心完成 | 本地和站点边界已实现 |
| BioContextPack | 完成 | C0-C6 已实现 |
| Agent provider | 完成 | local / DSH / TS Agent 可插拔 |
| MCP / Plugin | 完成 | 插件边界和 provider contract 已存在 |
| Harness / Eval | 完成 | trial、trace、assertion、provider eval |
| Security / Tenancy | 完成 | auth、audit、DSN/credential 边界、secret guard |
| Frontend / Story | 部分完成 | legacy + Vue；hero case 已进入 Vue |
| Desktop release | 进行中 | unsigned installer、manifest、update gate；证书阻塞 |
| Literature SAG2 | 暂停 | 无生产收益，保留离线实验 |

## 7. 工程治理与验证

当前基线：

```text
tests: 2,951 tests, OK (skipped=70)
routes: 470
endpoints: 456
migrations: 147
production code: 133,143
warning: 150,000
limit: 175,000
```

工程治理包括：

```text
SDD contracts
capability manifest
boundary map
DSH secret exposure guard
schema ownership guard
migration lock
change-size guard
budget guard
human merge approval
```

这些制度对项目质量有明显帮助，尤其体现在：

```text
provider 不接触凭据
audit 不被绕过
工具文档、论文、代码库分离
audit / approval / authority 边界稳定
```

## 8. 产品故事复盘

### 8.1 目前最有价值的叙事

> **AI 可以提出方案，但 SciPal 要证明它真的能工作。**

具体到 hero case：

```text
local_model 给出了看起来合法的 proposal
但它在重写文件时丢失了已有函数
SciPal 的 sandbox 测试捕获了失败
修正 proposal 后通过
```

这比“我们的 agent 很聪明”更有说服力。

### 8.2 不能让故事变成“平台工程故事”

如果对外只讲：

```text
tool contract
audit
scheduler
context pack
human gate
```

用户会觉得是内部基础设施，而不是解决具体问题。

正确的故事结构应是：

```text
问题：
  AI 能写科研代码，但谁保证它没有悄悄破坏已有行为？

证据：
  proposal 3/3，sandbox test 0/3

解决：
  SciPal 用测试、证据、审批和审计把“看起来对”变成“可验证”

结论：
  agent 可以工作，但 SciPal 决定它是否被接受
```

## 9. 做得好的地方

### 9.1 边界判断正确

```text
模型可替换
provider 可替换
authority 不丢
DSH 不是 runtime dependency
```

### 9.2 Evidence / provenance 是差异化

项目优先记录：

```text
证据来自哪里
参数为什么是这个值
失败如何出现
谁做的决定
```

而不是只优化“回答看起来多好”。

### 9.3 Human gate 是特性，不是阻力

```text
agent 不能批准 claim
agent 不能批准 ToolRelease
agent 不能绕过 arbitration
```

这是生命科学场景的正确方向。

### 9.4 真实评测暴露了问题

```text
local model proposal 3/3
sandbox test 0/3
```

这个发现比一个漂亮 demo 更有价值。

### 9.5 可插拔边界保持住了

SAG2 是离线插件，TS Agent 是 provider，DSH 是外部 runtime。  
没有让任何 provider 成为 SciPal authority 或 runtime dependency。

## 10. 不足与风险

### 10.1 故事和产品前台滞后于平台工程

内部能力很多，但用户不容易一眼看到：

```text
一个具体任务
一个失败
一个修复
一个人决策
一条证据链
```

### 10.2 高质量评测数据不够

```text
seed_100 旧 corpus
rebuild_20 覆盖有限
SAG2 兼容集只有 1 条 multi_hop
只有 3 个 code golden tasks
```

### 10.3 平台复杂度增长快

```text
2,951 tests
470 routes
147 migrations
133,143 production lines
```

已经接近 warning line，需要严格控制新功能。

### 10.4 真实外部验证不足

```text
没有真实用户长期使用
没有真实论文生产工作流
没有真实 HPC / CADD / WES / GWAS 验证
没有生产级签名证书
没有外部生态集成
```

### 10.5 桌面发布被证书阻塞

```text
installer 已构建
checksum 已生成
silent install 已通过
update gate 已实现
但 exe / installer 仍 NotSigned
```

不能把 unsigned local installer 包装成生产发布。

## 11. 最重要的经验教训

### 11.1 先做评测，再做算法

SAG2 的官方 benchmark 很强，但当前没有适合它的 multi-hop 实验集。  
继续实现容易变成自己证明自己。

### 11.2 proposal 和真实执行必须分开看

```text
proposal success != task success
```

### 11.3 平台不是价值本身

平台必须通过一个可以复述的案例产生价值：

```text
一个 agent 提出错误代码
  -> SciPal 用 sandbox 证伪
  -> 人类看到证据
  -> 系统保留 audit
```

### 11.4 不要用自签证书假装生产发布

B5 的签署流程、更新策略、manifest、installer 已经准备好；  
真正缺的是可信证书和实际签名。

### 11.5 不要同时追太多方向

过去同时存在：

```text
SAG2
TS Agent
B5
hero case
SAG2 文献调研
```

都有价值，但产品叙事需要收敛。

## 12. 当前状态

```text
GitHub dev / gitee dev / public main: synced
current pending PR: none for the mainline
SAG2: paused; offline plugin retained
B5: blocked on Authenticode certificate
Code Workbench Hero Case:
  script
  result
  report
  legacy page
  Vue workbench entry
```

当前没有发布级 signed desktop release。

## 13. 下一步建议

### P0：完成一个可复述的端到端 vertical

```text
Code Workbench Hero Case
  -> 页面
  -> demo 脚本
  -> 结果
  -> 一句明确故事
```

### P1：处理 B5

```text
如果拿到证书：
  签名 exe
  签名 installer
  verify release gate
  做 clean profile / upgrade test

如果拿不到证书：
  保持 B5 blocked
  不发布 unsigned installer
```

### P2：文献 RAG

```text
继续使用 hybrid
不新增 SAG2 生产实现
如果继续研究：
  先建当前 corpus 的人工 multi-hop gold set
  再跑 1-hop / 2-hop / decision-model 对比
```

### P3：外部验证

```text
真实生物信息学脚本
真实工具版本/参数
真实 sandbox
真实用户 review
真实 HPC / site job
```

### P4：控制复杂度

```text
不再新增没有明确用户的子系统
新增功能必须先有 use case
接近预算 warning line 时优先删减/收敛
```

## 14. 需要明确的决策

```text
1. 是否采购 / 使用 Authenticode 证书
2. 是否继续 SAG2 研究，还是正式归档
3. 是否把 hero case 做成对外 demo
4. 下一个真实外部验证场景是什么
5. 哪个子系统是产品主入口
```

## 附录 A：关键验证数字

```text
tests: 2,951, OK (skipped=70)
routes: 470
endpoints: 456
migrations: 147
production code: 133,143 / warning 150,000 / limit 175,000
```

## 附录 B：关键文档

```text
docs/architecture/SciPal-Positioning.md
docs/architecture/Bio-Platform-Architecture.md
docs/plans/2026-12-21-bio-agent-context-design.md
docs/plans/2026-12-22-pi-ts-agent-integration-plan.md
docs/plans/2026-12-22-sag2-literature-rag-plan.md
docs/ops/TS-Agent-Provider-Evaluation-2026-12-22.md
docs/ops/SAG2-Literature-GoNoGo-2026-12-22.md
docs/ops/Code-Workbench-Hero-Case-2026-12-23.md
docs/ops/desktop-release.md
docs/ops/desktop-signing-schedule.md
```

## 附录 C：一句话结论

> **SciPal 已经具备了可信科研执行基座的主要结构；下一阶段的真正任务，是用一个外部能理解的真实案例证明它，而不只是继续增加能力。**
