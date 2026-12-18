# SciPal Functional Map

> 面向非软件工程读者 / For readers who are not software engineers.

## 中文

![SciPal 功能图](assets/scipal-functional-map-zh.png)

### 怎么读

```text
1. 你提出目标、假设和约束。
2. SciPal 帮你找文献、代码、工具和数据证据。
3. 关键方案和执行由你确认。
4. 在批准范围内运行，产出图表、报告和 artifact。
5. 经过独立复核/仲裁，留下可追溯的结论。
```

### 三个关键保证

```text
证据可定位：每个结论能回到原文、代码或运行记录。
关键步骤由你确认：代码、实验和发布不会自动批准。
决策链可审计：谁提出、谁审批、改了什么都有记录。
```

### 它不是什么

```text
不自动替你做最终决定。
不把猜测当证据。
不用于临床或监管决策。
外部 Agent 和工具只是帮手，不是审批者。
```

## English

![SciPal Functional Map](assets/scipal-functional-map-en.png)

### How to read

```text
1. You set the goal, hypothesis and constraints.
2. SciPal gathers literature, code, tool and data evidence.
3. You confirm the plan and key execution steps.
4. Approved work runs and produces charts, reports and artifacts.
5. Independent review/arbitration leaves a traceable conclusion.
```

### Three key guarantees

```text
Evidence is locatable: every conclusion links to text, code or a run.
Key steps need your confirmation: code, experiments and releases are not auto-approved.
Decisions are auditable: who proposed, who approved and what changed are recorded.
```

### What it is not

```text
It does not replace your final judgement.
It does not treat guesses as evidence.
It is not for clinical or regulatory decisions.
External agents and tools help; they do not approve.
```

## 详细功能模块与工作流 / Detailed functional modules and workflow

### 中文详细版

![SciPal 功能模块与工作流](assets/scipal-functional-detailed-zh.png)

主流程：

```text
研究入口 → 知识检索 → 证据组织 → 人工确认
  → 代码能力 / 生物实验执行
  → 结果与产物 → 复核与结论
```

支撑能力（横跨主流程，不改变审批权）：

```text
回归试验台：试验、快照、断言、trace、回放、对比
审计与治理：审批记录、版本、冻结、权限、数据边界
可选 Agent / DSH：协助检索、分析、提出候选；不是必需依赖
```

### English detailed view

![SciPal functional modules and workflow](assets/scipal-functional-detailed-en.png)

Main flow:

```text
research intake → knowledge retrieval → evidence organization → human confirmation
  → code capability / bio experiment execution
  → results and artifacts → review and conclusion
```

Supporting capabilities (cross-cutting; they do not change approval authority):

```text
regression test bench: trials, snapshots, assertions, trace, replay, compare
audit & governance: approvals, versions, freezes, permissions, data boundaries
optional Agents / DSH: help retrieve, analyze and propose; not required dependencies
```

## Technical detail

- [Architecture](en/Architecture.md)
- [Bio Agent Code Boundary Table](Bio-Agent-Code-Boundary-Table.md)
- [Code Capability Golden Tasks](../ops/Code-Capability-Golden-Tasks-2026-12-18.md)
- [DSH ACP Provider Smoke](../ops/DSH-ACP-Provider-Smoke-2026-12-18.md)

Source artwork: `assets/scipal-functional-map-zh.svg`,
`assets/scipal-functional-map-en.svg`,
`assets/scipal-functional-detailed-zh.svg` and
`assets/scipal-functional-detailed-en.svg`.
