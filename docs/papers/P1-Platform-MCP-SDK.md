# P1 论文工作底稿：可审计科研 Agent 平台

> 日期：2026-11-17  
> 状态：架构/RQ/证据边界，未开写  
> 目标：arXiv 预印本，平台/系统论文

---

## 1. 暂定标题

```text
SciPal: An Auditable Scientific Agent Platform
with Bidirectional MCP and Removable Plugins
```

---

## 2. 核心定位

```text
SciPal 是可被编排的科研能力基座
不是多智能体调度器
```

三层边界：

```text
控制面：DSH / MCP / plugin registry
证据面：检索、论文、代码、审计记录
审计面：provenance / claim / queue
```

---

## 3. 双层 MCP

```mermaid
flowchart LR
  DSH[DSH / external agent] -->|MCP server: tools| APP[SciPal app]
  APP -->|MCP client: external skills| SKILL[External MCP servers]
  APP --> PLUG[Plugin SDK]
  PLUG --> DATA[data_sandbox]
  PLUG --> CITE[citation_integrity]
  PLUG --> BO[bayes_lab]
  APP --> AUDIT[Audit Record / queue]
```

北向：

```text
SciPal 作为 MCP server
DSH 调度 SciPal 工具
```

南向：

```text
SciPal 作为 MCP client
调用外部 skill / 工具
```

内部：

```text
Plugin SDK：进程内可选能力
```

---

## 4. 研究问题

RQ1：

```text
把工具边界放在 MCP，把内部扩展放在 plugin SDK，
是否比单体 agent 更容易扩展、隔离失败、保持审计？
```

RQ2：

```text
可删除插件是否真的能删除，而不是“目录挪走、core 仍依赖”？
```

RQ3：

```text
审计契约能否成为平台硬约束，而不是优化后的可选项？
```

---

## 5. 贡献

```text
C1 双向 MCP 边界
C2 插件契约 + 边界门禁
C3 审计硬约束
C4 可复现的 research preview
```

不是贡献：

```text
不是新模型
不是多智能体调度算法
不是 SOTA 检索
```

---

## 6. 已有证据

```text
route+method        306
tests               1438+
plugins             3
  data_sandbox      enabled=true
  citation_integrity enabled=false
  bayes_lab         enabled=false
```

已验证：

```text
data_sandbox 可禁用/删除，核心仍启动
插件不得 import core 内部
plugins.api 是稳定适配层
audit record / facet / claim / queue 已落地
```

---

## 7. 需要补的实验

### E1：扩展成本

```text
新增一个插件 vs 新增一个 core 路由
记录：改动文件数、LOC、测试数、review 时间
```

### E2：失败隔离

```text
插件异常/禁用/删除
核心是否仍启动
其他插件是否受影响
```

### E3：审计覆盖

```text
所有 evidence/QA 请求是否都有 audit
异常是否进入队列
```

### E4：外部用户

```text
1–3 个外部开发者
按 quickstart 跑通
记录阻塞点
```

---

## 8. 不能声称

```text
不能说 SciPal 是多智能体调度器
不能说插件一定提升开发效率
不能说 MCP 一定优于 in-process
不能说外部用户已经采用
```

可以声称：

```text
平台把协议边界、插件生命周期、审计契约做成了可检查的工程约束
```

---

## 9. 论文结构

```text
1 Introduction
2 Related Work: agent platforms, MCP, plugin systems
3 Architecture
4 Contracts and Gates
5 Evaluation
6 Limitations
7 Conclusion
```

---

## 10. 外部发布清单

```text
[ ] Docker quickstart
[ ] plugin template
[ ] API/ABI 版本策略
[ ] 最小 benchmark
[ ] audit 样例
[ ] LICENSE / CONTRIBUTING
[ ] 不含私有数据/密钥
```

---

## 11. 风险

```text
平台论文容易变成工程报告
需要至少一个外部插件/外部用户案例
MCP 生态变化快
插件 ABI 仍是 v1，可能破坏兼容
```

---

## 12. 一句话

```text
P1 的重点不是“我们又做了一个 agent”
而是“科研 agent 的扩展边界和审计边界可以被工程化约束”
```
