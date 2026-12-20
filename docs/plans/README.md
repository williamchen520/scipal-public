# 阶段计划

> 共 72 篇 · 分类索引，文件原路径不变

| 标题 | 摘要 | 文档 |
|---|---|---|
| 生信 Code Intelligence 工作台计划表 | SciPal 拥有、模型无关的代码分析/重写/治理工作台 | [2026-12-20-bio-code-intelligence-plan.md](2026-12-20-bio-code-intelligence-plan.md) |
| GraphRAG 插件预设计计划书 | --- | [GraphRAG插件-预设计计划书.md](../GraphRAG插件-预设计计划书.md) |
| P2：重建库 gold 与 before 基准 | --- | [P2-重建gold与before基准.md](../P2-重建gold与before基准.md) |
| PG-only 彻底收尾计划表 | --- | [PG-only彻底收尾计划表.md](../PG-only彻底收尾计划表.md) |
| PG-only 迁移工作报告 | --- | [PG-only迁移工作报告.md](../PG-only迁移工作报告.md) |
| SciPal PG-only 迁移总报告 | --- | [PG-only迁移总报告-2026-11-08.md](../PG-only迁移总报告-2026-11-08.md) |
| PostgreSQL 单栈迁移计划 | --- | [PostgreSQL单栈迁移计划.md](../PostgreSQL单栈迁移计划.md) |
| CodeRAG P0 执行计划 | --- | [CodeRAG-P0-execution-plan.md](../architecture/CodeRAG-P0-execution-plan.md) |
| CodeRAG P1：resolver 与跨文件边 | --- | [CodeRAG-P1.md](../architecture/CodeRAG-P1.md) |
| CodeRAG P2：query-aware repo map | --- | [CodeRAG-P2.md](../architecture/CodeRAG-P2.md) |
| P1 论文工作底稿：可审计科研 Agent 平台 | --- | [P1-Platform-MCP-SDK.md](../papers/P1-Platform-MCP-SDK.md) |
| Codegraph Binding Plan | import-map AST imports | [00-binding-runtime-plan.md](codegraph/00-binding-runtime-plan.md) |
| Unified Ingestion Plan | Two entry points currently carry logic that belongs to the server: | [00-unified-ingestion-plan.md](ingestion/00-unified-ingestion-plan.md) |
| SciPal 主链计划表（2026-11-25） | 跑通一条真实 claim 的完整正式链： | [mainline-2026-11-25.md](mainline-2026-11-25.md) |
| SciPal Readiness Plan (2026-11-26) | 把已经跑通的主链从“可演示”提升到“可重复、可审计、不可误发布”。 | [readiness-2026-11-26.md](readiness-2026-11-26.md) |
| SciPal Orchestrator Scheduler Design | Add a durable task execution layer; SciPal Orchestrator owns runtime orchestration, DSH is build-time only. | [00-design.md](scheduler/00-design.md) |
| 方案表：在线命中自动本地化（双轨制） | --- | [D-online-dual-track.md](search/D-online-dual-track.md) |
| S1 方案表：召回基线评测 | --- | [S1-recall-baseline.md](search/S1-recall-baseline.md) |
| S2 召回改进方案 | --- | [S2-retrieval-recall.md](search/S2-retrieval-recall.md) |
| S3 数据质量与产品收口 | --- | [S3-recall-product.md](search/S3-recall-product.md) |
| 单租户交付执行计划总表 | --- | [00-execution-plan.md](single-tenant/00-execution-plan.md) |
| A 计划表：标注层 | --- | [A-annotations.md](single-tenant/A-annotations.md) |
| 方案表：A 标注层 + B 引用网络 | --- | [AB-annotations-citations.md](single-tenant/AB-annotations-citations.md) |
| B 计划表：外部 ID 与引用网络 | --- | [B-citations.md](single-tenant/B-citations.md) |
| 方案表：HTML-first 批量入库 | --- | [H-html-batch.md](single-tenant/H-html-batch.md) |
| H0 计划表：HTML Batch CLI | --- | [H0-html-batch.md](single-tenant/H0-html-batch.md) |
| H1 计划表：Nature / PMC HTML Adapter | --- | [H1-nature-pmc-adapter.md](single-tenant/H1-nature-pmc-adapter.md) |
| H2 计划表：HTML 质量门禁 | --- | [H2-html-quality-gate.md](single-tenant/H2-html-quality-gate.md) |
| H3 计划表：HTML 失败后 PDF Fallback | --- | [H3-pdf-fallback.md](single-tenant/H3-pdf-fallback.md) |
| H4 计划表：Cell / JS 页面适配 | --- | [H4-cell-js-adapter.md](single-tenant/H4-cell-js-adapter.md) |
| N0 计划表：单租户导入管线 | --- | [N0-import-pipeline.md](single-tenant/N0-import-pipeline.md) |
| N1 计划表：审查与发布门禁 | --- | [N1-review-publish.md](single-tenant/N1-review-publish.md) |
| N2 计划表：Watch 自动入库 | --- | [N2-watch-auto-ingest.md](single-tenant/N2-watch-auto-ingest.md) |
| N3 计划表：薄插件层 | --- | [N3-thin-adapters.md](single-tenant/N3-thin-adapters.md) |
| U0 计划表：前端批量上传 staging | --- | [U0-upload-staging.md](single-tenant/U0-upload-staging.md) |
| U1 计划表：Import Queue + Worker | --- | [U1-import-queue.md](single-tenant/U1-import-queue.md) |
| U2 计划表：DSH 本地路径导入 | --- | [U2-dsh-local-import.md](single-tenant/U2-dsh-local-import.md) |
| Small-Team DSH × SciPal Platform Plan | Do not build a full scheduler or platform control plane now. | [00-dsh-scipal-platform-plan.md](small-team/00-dsh-scipal-platform-plan.md) |
| Subsystem Completion Plan | codegraph P1/P2/P3 DONE | [00-completion-plan.md](subsystems/00-completion-plan.md) |
| S7 / S8 Activation Decision | S7 Hypothesis Manager DEFERRED | [S7-S8-activation-decision.md](subsystems/S7-S8-activation-decision.md) |
| S7 / S8 单用户设计切口 | 单用户 → 自动收集 + 人工审阅 + 个人工作结论 | [S7-S8-single-user-seams.md](subsystems/S7-S8-single-user-seams.md) |
| S9: Durable Hypothesis Collect | human defines hypothesis / query | [S9-hypothesis-collect.md](subsystems/S9-hypothesis-collect.md) |
| S9: Hypothesis Watch Loop | every interval | [S9-hypothesis-watch.md](subsystems/S9-hypothesis-watch.md) |
| 租户联邦执行计划总表 | --- | [00-execution-plan.md](tenant-federation/00-execution-plan.md) |
| 决策记录：Tenant-ready 单租户优先 | --- | [DECISION-single-tenant-first.md](tenant-federation/DECISION-single-tenant-first.md) |
| E0 计划表：Capability 与 Resource Scope 模型 | --- | [E0-capability-scope.md](tenant-federation/E0-capability-scope.md) |
| E1 计划表：Federation Catalog 与星形约束 | --- | [E1-federation-catalog.md](tenant-federation/E1-federation-catalog.md) |
| E2 计划表：Tenant Provisioning | --- | [E2-tenant-provisioning.md](tenant-federation/E2-tenant-provisioning.md) |
| S0 计划表：TenantContext 单租户优先 | --- | [S0-tenant-context.md](tenant-federation/S0-tenant-context.md) |
| scipal-guard P1：实体词表校验 | --- | [scipal-guard-P1.md](../scipal-guard-P1.md) |
| 备选计划表 | --- | [备选计划表.md](../备选计划表.md) |
| 2026年10月工作日志 | 改动文件：apiserver.py、services/review/taskmanager.py（仅 create/complete/fail）、 | [2026-10.md](../工作日志/2026-10.md) |
| 开发主线计划表 | 先完成计划表 | [开发-主线计划.md](../开发-主线计划.md) |
| 实验报告：Phase C — SciFact 句级检索与 chunk 策略 | --- | [报告-PhaseC-SciFact.md](../报告-PhaseC-SciFact.md) |
| PostgreSQL 纯净化路线图与 Schema 差异 | 生产 SQLite： | [架构-PG纯净化路线.md](../架构-PG纯净化路线.md) |
| Phase 0 完成记录：Schema Parity | 新增 PG 表： | [架构-Phase0-完成记录.md](../架构-Phase0-完成记录.md) |
| Phase 1 Canary：Projects + Experiments | image built from 2283d21 | [架构-Phase1-Canary.md](../架构-Phase1-Canary.md) |
| Phase 1：Experiments 写路径（核心片） | createexperiment | [架构-Phase1-Experiments写路径.md](../架构-Phase1-Experiments写路径.md) |
| Phase 1：Projects 写路径 PG-primary（第一片） | 已迁移： | [架构-Phase1-Projects写路径.md](../架构-Phase1-Projects写路径.md) |
| Phase 2：Claims / Reviews 写路径（第一片） | review/systematic.createproject | [架构-Phase2-ClaimsReviews写路径.md](../架构-Phase2-ClaimsReviews写路径.md) |
| Phase 2：Figures / Tables 不是运行时写路径 | 运行时 services/search/ingest.py： | [架构-Phase2-FiguresTables说明.md](../架构-Phase2-FiguresTables说明.md) |
| Phase 2：Online / Preprint 写路径 | importnewpapers： | [架构-Phase2-OnlinePreprint写路径.md](../架构-Phase2-OnlinePreprint写路径.md) |
| Phase 2：Papers Ingest 写路径（第一片） | services/search/ingest.py 在写 SQLite 之前： | [架构-Phase2-PapersIngest写路径.md](../架构-Phase2-PapersIngest写路径.md) |
| Phase 2 Watch Canary | image rebuilt from watch PG-first code | [架构-Phase2-WatchCanary.md](../架构-Phase2-WatchCanary.md) |
| Phase 2：Watch Runs / Items / Seen 写路径 | createrun | [架构-Phase2-WatchData写路径.md](../架构-Phase2-WatchData写路径.md) |
| Phase 2：Watch Profile Journals 写路径 | setjournals delete + insert | [架构-Phase2-WatchJournals写路径.md](../架构-Phase2-WatchJournals写路径.md) |
| Phase 2：Watch Profile 写路径（第一片） | createprofile | [架构-Phase2-WatchProfile写路径.md](../架构-Phase2-WatchProfile写路径.md) |
| 架构状态：tenant-ready 单租户架构与 Phase 2 Roadmap | --- | [架构-租户状态与Phase2Roadmap.md](../架构-租户状态与Phase2Roadmap.md) |
| 代码增强 RAG v1 计划表 | --- | [计划-代码增强RAG-v1.md](../计划-代码增强RAG-v1.md) |
| 代码增强 RAG：SciPal 平台模块方案与 v1 计划 | --- | [计划-代码增强RAG-平台模块-v1.md](../计划-代码增强RAG-平台模块-v1.md) |
| 生信代码 RAG 计划书 | --- | [计划-生信代码RAG.md](../计划-生信代码RAG.md) |
| 1. PR 总览 | - 合并时间：2026-10-28 | [项目里程碑数据表.md](../项目里程碑数据表.md) |
