# SciPal 定位：科研证据、执行与治理基座

> Date: 2026-12-22  
> Status: positioning decision  
> 一句话：SciPal 不是让模型更自由，而是让模型的行动可以被科学地信任。

## 1. 我们没有在做的东西

SciPal 不是又一个以模型为中心的 agent 框架，也不是单纯的 RAG 应用。

常见的 agent / RAG 平台通常以这些能力为主线：

```text
LLM
  + prompt
  + embedding / vector DB
  + memory
  + tools
  + multi-agent orchestration
  + chat UI
  + observability
```

它们主要回答：

```text
模型能不能更会回答？
模型能不能调工具？
模型能不能自主规划？
模型能不能记住历史？
模型能不能自动完成更多步骤？
```

这些能力重要，但它们不是 SciPal 的全部，也不是 SciPal 的中心。

## 2. SciPal 实际是什么

SciPal 是围绕科研状态、证据、执行和治理构建的基座：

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

因此，SciPal 更准确的定位是：

> **Scientific Evidence, Execution and Governance Substrate**

中文可以写成：

> **科研证据、执行与治理基座**

Agent 是这个基座上的一个参与者，不是基座本身。

## 3. 与常见 agent / RAG 平台的区别

| 维度 | 常见 agent / RAG 平台 | SciPal |
|---|---|---|
| 中心 | 模型、prompt、上下文窗口 | 科研状态、证据、执行和治理 |
| 权威状态 | session、向量库、工具日志 | case、run、evidence、claim、approval、audit |
| 记忆 | 聊天记忆、向量记忆 | BioContextPack + evidence refs + task trace |
| 工具 | 通用工具 / API | ToolContract / ToolRelease / 参数版本 / sandbox |
| 执行 | agent 自己执行 | scheduler / worker / sandbox / site job |
| 人类 | 偶尔确认 | 治理链中的正式节点 |
| 成功标准 | 回答好、演示顺、任务自主完成 | 可复现、可追溯、边界正确、经过审阅 |
| 失败处理 | 重试、重新规划 | incident / repair record / checkpoint / human review |
| 模型 | 核心、默认不可替换 | 可插拔 provider，不是 authority |

核心差异不是“有没有 agent runtime”，而是：

```text
常见平台：model-first / agent-first
SciPal： governance-first / evidence-first / execution-first
```

## 4. 为什么它看起来不像网上的 agent

这通常来自四个结构性原因。

### 4.1 我们没有一个默认的“聊天 agent”

常见 agent 产品首先展示：

```text
聊天窗口
持续 session
思考 -> 工具 -> 结果流
```

SciPal 首先展示的是：

```text
case
task graph
run
tool release
evidence
review / approval
audit
```

Agent 在这个系统里可以是临时参与者，而不是整个产品。

### 4.2 模型被放在可替换的位置

SciPal 可以运行：

```text
local model
DSH
Pi TS Agent
未来的其他 provider
```

这些 provider 都可以退出，但以下内容不能丢：

```text
case
evidence
approval
audit
version
```

这使 SciPal 更像科研基础设施，而不是消费级 agent 产品。

### 4.3 我们优化的是“可信失败”

生信任务最危险的往往不是失败，而是：

```text
看起来成功了
但参数错了
工具版本错了
数据错了
引用错了
没有经过人审
```

所以 SciPal 大量工作花在：

```text
版本
provenance
数据边界
测试
审批
审计
可回放
```

这些内容天然不如“agent 自动完成 20 步操作”那么像 demo。

### 4.4 它从证据链出发，不是从 chat 出发

SciPal 的主线是：

```text
paper -> paragraph -> claim -> evidence -> review -> publication
```

后来才扩展出：

```text
code workbench
tool release
sandbox
agent runtime
```

所以它更接近：

```text
科研证据与执行控制面
```

而不是：

```text
chat-first agent application
```

## 5. 我们没有落后，而是在不同的轴上竞争

网上潮流主要衡量：

```text
自主性
工具能力
多轮交互
长期记忆
自我改进
```

SciPal 主要衡量：

```text
可复现性
证据正确性
工具与参数版本
数据边界
人类决策权
失败可追踪性
```

一个示意：

```text
一般 agent 平台：让模型做更多
SciPal：让模型做过的事情可被信任
```

这不是反潮流，而是选择了一个更窄、更重的方向。

## 6. 应该借鉴潮流的部分

我们可以借：

```text
可见的 agent session
streaming 工具调用
上下文压缩
skills / extensions
provider 切换
交互式任务体验
```

不该借：

```text
模型自己批准自己
聊天记忆作为权威状态
provider 自动修改 authority
无限制 shell / DB / network
把 demo 自主性当作科学可靠性
```

## 7. 正确的产品分层

```text
SciPal Base
  证据 / 执行 / 治理 / 审计

BioAgent Runtime
  Pi TS Agent / DSH / local model
  会话 / 工具循环 / compaction / stream

Domain Applications
  code workbench
  literature RAG
  bio analysis
  review / arbitration
```

用户应该看到：

```text
agent 在前台工作
```

但每一步都应落到：

```text
SciPal 的权威状态、证据、权限和审计
```

这也是为什么当前最需要补的不是更多 provider，而是：

```text
agent 可见层：
  plan
  tool calls
  context sources
  pending human decisions
  final evidence chain
```

## 8. 对外表达

可以这样介绍 SciPal：

> SciPal 是一个面向生命科学的科研证据、执行与治理基座。它不把模型的聊天记忆当成事实，而是把 case、evidence、tool release、execution、approval 和 audit 作为权威状态。本地模型、DSH 和 Pi Agent 都可以作为可插拔 provider 接入。

也可以更短：

> **SciPal 不是让模型更自由，而是让模型的行动可以被科学地信任。**

## 9. 当前定位判断

```text
不是 agent-first 平台
不是 RAG-only 平台
不是模型服务
不是单纯的 workflow engine

是 governance-first / evidence-first 的科研执行基座
同时在补 agent-native 的交互与运行时层
```

记住一点：

> 如果用户只看到 case、run、审批和审计，可能会问“agent 在哪”；
> 如果用户只看到聊天和工具调用，可能会问“这为什么可信”。
> SciPal 要同时回答这两个问题，但权威答案永远在 Base，不在 provider。
