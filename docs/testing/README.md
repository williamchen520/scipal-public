# 测试报告

> 共 51 篇 · 分类索引，文件原路径不变

| 标题 | 摘要 | 文档 |
|---|---|---|
| 1 万篇扩容结果 | papers 10,102 | [1万篇扩容结果.md](../1万篇扩容结果.md) |
| Contextual Retrieval（段落上下文索引） | python -m builddb.buildcontextualparagraphindex | [Contextual-Retrieval.md](../Contextual-Retrieval.md) |
| SciFact 外部评测：pgvector vs Chroma | --- | [G4-SciFact评测.md](../G4-SciFact评测.md) |
| P1 主库回填结果 | --- | [P1-主库回填结果.md](../P1-主库回填结果.md) |
| P1.1 测试基线分类 | --- | [P1.1测试基线分类.md](../P1.1测试基线分类.md) |
| P1.1 测试基线收口 | --- | [P1.1测试基线收口.md](../P1.1测试基线收口.md) |
| P2 兼容视图与双写结果 | --- | [P2-双写结果.md](../P2-双写结果.md) |
| P3a 金标映射烟测 | --- | [P3a-金标映射烟测.md](../P3a-金标映射烟测.md) |
| P3b Bench 结构 Smoke 结果 | --- | [P3b-bench-smoke结果.md](../P3b-bench-smoke结果.md) |
| P4 最终切换结果 | --- | [P4-最终切换结果.md](../P4-最终切换结果.md) |
| P4b1 连接拆分结果 | --- | [P4b1-连接拆分结果.md](../P4b1-连接拆分结果.md) |
| P4b2a 写路径归属结果 | --- | [P4b2a-写路径归属结果.md](../P4b2a-写路径归属结果.md) |
| P4b2b1 租户表试点结果 | --- | [P4b2b1-租户表试点结果.md](../P4b2b1-租户表试点结果.md) |
| P4b2b2 项目/实验/Claim 租户表结果 | --- | [P4b2b2-项目实验Claim结果.md](../P4b2b2-项目实验Claim结果.md) |
| P4b2b3 tasks / watch 租户表结果 | --- | [P4b2b3-tasks-watch结果.md](../P4b2b3-tasks-watch结果.md) |
| P4c 撤销 public 写结果 | --- | [P4c-撤销public写结果.md](../P4c-撤销public写结果.md) |
| P4c2 剩余业务写迁移结果 | --- | [P4c2-剩余业务写结果.md](../P4c2-剩余业务写结果.md) |
| P4f 独立开发库结果 | --- | [P4f-独立开发库结果.md](../P4f-独立开发库结果.md) |
| P4g 开发库测试结果 | --- | [P4g-开发库测试结果.md](../P4g-开发库测试结果.md) |
| P4g 开发库种子结果 | --- | [P4g-开发库种子结果.md](../P4g-开发库种子结果.md) |
| P4h 测试后端分组结果 | --- | [P4h-测试后端分组结果.md](../P4h-测试后端分组结果.md) |
| P5 联邦检索结果 | --- | [P5-联邦检索结果.md](../P5-联邦检索结果.md) |
| P6 联邦检索 API / MCP 结果 | --- | [P6-联邦检索API结果.md](../P6-联邦检索API结果.md) |
| P7 客户端入库追踪结果 | --- | [P7-客户端入库追踪结果.md](../P7-客户端入库追踪结果.md) |
| QA 答案级评测（异步） | 本地 7B 单题生成约 20–50 秒，同步 /api/qa/ask 容易超时。 | [QA答案级评测.md](../QA答案级评测.md) |
| QA 预算评测（简单/复杂 × top10/top20） | services/qa/budget.py： | [QA预算评测.md](../QA预算评测.md) |
| 审计优先的检索：原则与契约 | --- | [Audit-First-Retrieval.md](../architecture/Audit-First-Retrieval.md) |
| CodeRAG 行业评测标准对照 | --- | [CodeRAG-benchmark-standards.md](../architecture/CodeRAG-benchmark-standards.md) |
| CodeRAG 外部方案对照 | --- | [CodeRAG-external-benchmark.md](../architecture/CodeRAG-external-benchmark.md) |
| 方案 1 评估：代码领域训练 + 代码感知模型 | --- | [CodeRAG-option1-evaluation.md](../architecture/CodeRAG-option1-evaluation.md) |
| 评测治理：两次阈值事件的制度化防复发 | --- | [Evaluation-Governance.md](../architecture/Evaluation-Governance.md) |
| 关系感知检索 ADR | --- | [Relation-Aware-Retrieval-ADR.md](../architecture/Relation-Aware-Retrieval-ADR.md) |
| 检索配置优化：LLM 诊断 vs 贝叶斯优化 | --- | [Retrieval-Config-Optimization-Evaluation.md](../architecture/Retrieval-Config-Optimization-Evaluation.md) |
| 检索失败分类工作表（S1 held-out） | --- | [Retrieval-Failure-Taxonomy.md](../architecture/Retrieval-Failure-Taxonomy.md) |
| 检索研究：决策与执行计划表 | --- | [Retrieval-Research-Decision-Plan.md](../architecture/Retrieval-Research-Decision-Plan.md) |
| 检索 Trace（P1） | --- | [Retrieval-Trace.md](../architecture/Retrieval-Trace.md) |
| Benchmark PostgreSQL 策略（Route B） | --- | [benchmark-PostgreSQL策略.md](../benchmark-PostgreSQL策略.md) |
| P2 论文工作底稿：Audit-First Scientific Retrieval | --- | [P2-Audit-First-Retrieval.md](../papers/P2-Audit-First-Retrieval.md) |
| P3 论文工作底稿：CodeRAG 证据约束代码实现 | --- | [P3-CodeRAG-Benchmark.md](../papers/P3-CodeRAG-Benchmark.md) |
| 1. 分工 | - query 归一化； | [云端模型评测.md](../云端模型评测.md) |
| 全站端点分层烟测：A 组结果 | tested 31 | [全站端点分层烟测-A组结果.md](../全站端点分层烟测-A组结果.md) |
| 全站端点分层烟测：B 组结果 | tested 14 | [全站端点分层烟测-B组结果.md](../全站端点分层烟测-B组结果.md) |
| 全站端点分层烟测：C 组结果 | tested 5 | [全站端点分层烟测-C组结果.md](../全站端点分层烟测-C组结果.md) |
| 全站端点分层烟测计划 | --- | [全站端点分层烟测计划.md](../全站端点分层烟测计划.md) |
| 召回架构：10 题 vs 20 题逐题对账 | --- | [召回架构-10vs20逐题对账.md](../召回架构-10vs20逐题对账.md) |
| 实验报告：PaperQA2 适配烟测 | --- | [报告-PaperQA2-适配烟测.md](../报告-PaperQA2-适配烟测.md) |
| 数据层与评测工作计划 | --- | [数据层与评测工作计划.md](../数据层与评测工作计划.md) |
| 脏数据治理与入库追踪设计 | --- | [数据质量与入库追踪设计.md](../数据质量与入库追踪设计.md) |
| 代码 RAG 评测栈与 DSH 对照计划 v1 | --- | [计划-代码RAG评测栈-v1.md](../计划-代码RAG评测栈-v1.md) |
| 1. 三种单元 | - 按段落契约，top10 已经有 0.75 的句子覆盖（100 题），30 题为 0.8462； | [证据与评测契约.md](../证据与评测契约.md) |
| 1. 金标准（E1） | - 文件：eval/gold/seed100.jsonl（30 curated + 70 auto）； | [评测说明.md](../评测说明.md) |
