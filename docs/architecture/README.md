# 架构规范

> 共 319 篇 · 分类索引，文件原路径不变

Personal baseline 入口：

- [Personal Baseline Architecture](assets/personal-baseline-architecture.svg)
- [Personal Baseline Completion Review](../audits/Personal-Baseline-Completion-Review.md)
- [Personal Runbook](../ops/Personal-Runbook.md)
- [BioAgent 代码生产能力 — 设计边界表（讨论稿）](Bio-Agent-Code-Boundary-Table.md)
- [Engineering E1–E16 Retrospective](../plans/2026-12-26-engineering-retrospective.xlsx)
- [Plugin SDK](Plugin-SDK.md) / [Decision Trace](Decision-Trace.md)

| 标题 | 摘要 | 文档 |
|---|---|---|
| SciPal 研发时间轴 / Changelog | --- | [Changelog.md](../Changelog.md) |
| Google CoE（Chain-of-Evidence）对照与借鉴 | --- | [CoE-对照与借鉴.md](../CoE-对照与借鉴.md) |
| Sci-Pal Data Layer Architecture V2 | --- | [DATA_LAYER_ARCHITECTURE_V2.md](../DATA_LAYER_ARCHITECTURE_V2.md) |
| DSH 配置：模型分层与数据隔离 | { | [DSH-模型分层配置.md](../DSH-模型分层配置.md) |
| DSH（DeepSeek Harness）契约要点 — 核对于官方文档 | --- | [DSH契约要点.md](../DSH契约要点.md) |
| Git 分支保护与本地钩子 | 入口： | [Git-分支保护与钩子.md](../Git-分支保护与钩子.md) |
| GitHub 私有主仓 + 公开快照 + Gitee 镜像 | - `github` 私有主仓；`public` = scipal-public 脱敏快照；`origin` = Gitee | [GitHub主仓与Gitee镜像.md](../GitHub主仓与Gitee镜像.md) |
| Project Handover Guide | This document is the first thing a new maintainer should read after .dshrules | [HANDOVER.md](../HANDOVER.md) |
| SciPal MCP 化与 DSH 大脑：总方案 | --- | [MCP化与DSH大脑-总方案.md](../MCP化与DSH大脑-总方案.md) |
| SciPal MCP 化与 DSH 大脑：细化策略 | --- | [MCP化与DSH大脑-细化策略.md](../MCP化与DSH大脑-细化策略.md) |
| P3：sentence backend 接入 | --- | [P3-sentence-backend接入.md](../P3-sentence-backend接入.md) |
| P3b PMC OA 语料清单 | downloaded 25 | [P3b-PMC-OA语料清单.md](../P3b-PMC-OA语料清单.md) |
| P4b：只读语料切换 | --- | [P4b-只读语料切换.md](../P4b-只读语料切换.md) |
| P4c3 owner 写边界 | --- | [P4c3-owner写边界.md](../P4c3-owner写边界.md) |
| P5 清理记录 | 旧库 scipalbench -> 重命名 -> DROP | [P5-清理.md](../P5-清理.md) |
| PDF 三引擎联合解析（Docling + GROBID + MinerU） | XML（PMC）走独立结构化导入，不参与此流水线。 | [PDF解析-三引擎联合.md](../PDF解析-三引擎联合.md) |
| Production Runbook (draft) | cd D:\sciPal | [RUNBOOK.md](../RUNBOOK.md) |
| Research Logs Index | --- | [Research_Logs_Index.md](../Research_Logs_Index.md) |
| 无域名公网 HTTPS：Tailscale Funnel | --- | [TLS-公网Funnel.md](../TLS-公网Funnel.md) |
| Windows 开发警示与跨平台规范 | --- | [Windows开发警示与跨平台规范.md](../Windows开发警示与跨平台规范.md) |
| ADR-001：机器守卫的范围 | 日期：2026-11-09 | [ADR-001-guard-scope.md](../adr/ADR-001-guard-scope.md) |
| ADR-002: PostgreSQL single-stack for retrieval and audit | - Date: 2026-11-04 | [ADR-002-postgresql-single-stack.md](../adr/ADR-002-postgresql-single-stack.md) |
| ADR-003: Tenant-ready single-tenant delivery before full enterprise SaaS | - Date: 2026-11-14 | [ADR-003-tenant-ready-single-tenant.md](../adr/ADR-003-tenant-ready-single-tenant.md) |
| ADR-004: Audit-first retrieval over aggregate recall alone | - Date: 2026-11-18 | [ADR-004-audit-first.md](../adr/ADR-004-audit-first.md) |
| AI 辅助开发的三个阶段 | --- | [AI-Assisted-Development-Stages.md](AI-Assisted-Development-Stages.md) |
| AgentManifest / AgentResult / ArbitrationIntake 契约设计 | D1 Agent 必须可插件化扩展 | [Agent-Contracts-Design.md](Agent-Contracts-Design.md) |
| Current state | logs: docker compose logs | [Alerting.md](Alerting.md) |
| App Factory Design (proposal) | --- | [App-Factory-Design.md](App-Factory-Design.md) |
| 仲裁回路独立化设计 | 当前仲裁不是独立回路，而是 claim 的仲裁状态机： | [Arbitration-Independence.md](Arbitration-Independence.md) |
| 仲裁回路：Proposal / Batch Review 设计 | 状态：设计已评审；Stage 1（schema）已实现，业务逻辑未接 | [Arbitration-Proposal-Review.md](Arbitration-Proposal-Review.md) |
| Artifact Center | /artifacts.html | [Artifact-Center.md](Artifact-Center.md) |
| Artifact KB Bundle — Formal Scheme | Canonical artifact is JSON. Human-facing renditions are optional. PDF is never | [Artifact-KB-Bundle.md](Artifact-KB-Bundle.md) |
| Artifact Output Storage | 默认： | [Artifact-Output-Storage.md](Artifact-Output-Storage.md) |
| 审计指标 | --- | [Audit-Metrics.md](Audit-Metrics.md) |
| 审计复核回路计划书 | --- | [Audit-Review-Plan.md](Audit-Review-Plan.md) |
| BO Lab 插件（W1） | --- | [Bayes-Lab-Plugin.md](Bayes-Lab-Plugin.md) |
| Bio Agent 门禁决策表 | agentplugins/sdk/contracts.py | [Bio-Agent-Gate-Decision.md](Bio-Agent-Gate-Decision.md) |
| CI Enforcement | GitHub Free private repository: branch protection / rulesets unavailable | [CI-Enforcement.md](CI-Enforcement.md) |
| PRE-002 Change Risk Gate (v2) | Size is report-only; path and test-integrity risk are enforced at PR/local merge gate. | [Change-Size-Precheck.md](Change-Size-Precheck.md) |
| 引用完整性插件 | --- | [Citation-Integrity-Plugin.md](Citation-Integrity-Plugin.md) |
| Claim Evidence Audit | GET /api/claims/<claimid>/evidence-audit audits the stored sentence evidence | [Claim-Evidence-Audit.md](Claim-Evidence-Audit.md) |
| Claim Sign-off Artifact | A formal claim can emit an independent sign-off artifact from Claims. | [Claim-Signoff.md](Claim-Signoff.md) |
| ADR：生产代码预算 150k | --- | [Code-Budget-ADR.md](Code-Budget-ADR.md) |
| 代码审查：审计账本与 outbox | --- | [Code-Review-2026-11-18.md](Code-Review-2026-11-18.md) |
| 0.85 门槛溯源 | --- | [CodeRAG-0.85-origin.md](CodeRAG-0.85-origin.md) |
| P0.4d 100k 文件树：过滤收益校准 | --- | [CodeRAG-100k-filter-calibration.md](CodeRAG-100k-filter-calibration.md) |
| P0.4b 文件级 1M：阻塞记录 | --- | [CodeRAG-1M-filetree-blocker.md](CodeRAG-1M-filetree-blocker.md) |
| P0.4b 1M 文件树：完成但性能不合格 | --- | [CodeRAG-1M-filetree.md](CodeRAG-1M-filetree.md) |
| CodeRAG 1M units Zoekt 压测 | --- | [CodeRAG-1M-pilot.md](CodeRAG-1M-pilot.md) |
| P0.4 真实 Repo 级 1M 压测 | --- | [CodeRAG-1M-repo-pilot.md](CodeRAG-1M-repo-pilot.md) |
| CodeRAG BM25 vs codeRAG（200 条 per-library） | --- | [CodeRAG-BM25-vs-codeRAG.md](CodeRAG-BM25-vs-codeRAG.md) |
| CodeRAG C0：集成与隔离 | --- | [CodeRAG-C0-integration.md](CodeRAG-C0-integration.md) |
| CodeRAG C1：隔离、增量、共享模型 | --- | [CodeRAG-C1.md](CodeRAG-C1.md) |
| CodeRAG C2：跨快照、源卫生、JS/TS 与 held-out | --- | [CodeRAG-C2.md](CodeRAG-C2.md) |
| CodeRAG C3：检索质量冲刺 | --- | [CodeRAG-C3.md](CodeRAG-C3.md) |
| CodeRAG Python 自然语言诊断 | --- | [CodeRAG-Python-NL.md](CodeRAG-Python-NL.md) |
| CodeRAG Python 手工 held-out | --- | [CodeRAG-Python-manual.md](CodeRAG-Python-manual.md) |
| CodeRAG S1 基线：10 库 / 100 条 per-library | --- | [CodeRAG-S1-baseline.md](CodeRAG-S1-baseline.md) |
| CodeRAG W0：CoIR 基线 | --- | [CodeRAG-W0-coir-baseline.md](CodeRAG-W0-coir-baseline.md) |
| CodeRAG W0–W5 收口状态 | --- | [CodeRAG-W5-status.md](CodeRAG-W5-status.md) |
| CodeRAG 检索算法对比 | --- | [CodeRAG-algorithms.md](CodeRAG-algorithms.md) |
| CodeRAG 实现盘点 | --- | [CodeRAG-audit.md](CodeRAG-audit.md) |
| CodeRAG 能力总表与执行沙箱冻结 | --- | [CodeRAG-capability-roadmap.md](CodeRAG-capability-roadmap.md) |
| CodeRAG 工程计划表 v2 | --- | [CodeRAG-engineering-plan-v2.md](CodeRAG-engineering-plan-v2.md) |
| CodeRAG 工程计划表 | --- | [CodeRAG-engineering-plan.md](CodeRAG-engineering-plan.md) |
| CodeRAG 版本与环境能力审计 | --- | [CodeRAG-environment-capabilities.md](CodeRAG-environment-capabilities.md) |
| CodeRAG 项目总结报告 | --- | [CodeRAG-final-report.md](CodeRAG-final-report.md) |
| CodeRAG：大厂/开源是否微调检索模型 | --- | [CodeRAG-finetune-survey.md](CodeRAG-finetune-survey.md) |
| CodeRAG 功能缺口审计 | --- | [CodeRAG-gap-audit.md](CodeRAG-gap-audit.md) |
| CodeRAG Graph Coverage（W2） | --- | [CodeRAG-graph-coverage.md](CodeRAG-graph-coverage.md) |
| Held-out 独立复核包（bm25_map / offset 40） | --- | [CodeRAG-holdout40-review-packet.md](CodeRAG-holdout40-review-packet.md) |
| 正式 Held-out 复验：bm25_map / offset 40 | --- | [CodeRAG-holdout40-validation.md](CodeRAG-holdout40-validation.md) |
| CodeRAG Hybrid：BM25 + codeRAG | --- | [CodeRAG-hybrid.md](CodeRAG-hybrid.md) |
| CodeRAG 代码实现能力计划（L6.1） | --- | [CodeRAG-implementation-plan.md](CodeRAG-implementation-plan.md) |
| CodeRAG 调查表与执行计划 | --- | [CodeRAG-investigation-plan.md](CodeRAG-investigation-plan.md) |
| CodeRAG 物理隔离与 workspace 审计 | --- | [CodeRAG-isolation-audit.md](CodeRAG-isolation-audit.md) |
| CodeRAG PR body 真实 query 基线 | --- | [CodeRAG-pr-body-baseline.md](CodeRAG-pr-body-baseline.md) |
| CodeRAG PR body 人工 held-out | --- | [CodeRAG-pr-body-manual.md](CodeRAG-pr-body-manual.md) |
| CodeRAG 生产取舍、扩展预案与微调复审 | --- | [CodeRAG-production-finetune-review.md](CodeRAG-production-finetune-review.md) |
| CodeRAG 产品化计划表（P0） | --- | [CodeRAG-productization-plan.md](CodeRAG-productization-plan.md) |
| CodeRAG 真实日志 / 人工 gold / 代码感知模型方案 | --- | [CodeRAG-query-gold-model-plan.md](CodeRAG-query-gold-model-plan.md) |
| CodeRAG 真实 PR query 基线 | --- | [CodeRAG-real-pr-baseline.md](CodeRAG-real-pr-baseline.md) |
| CodeRAG 代码入库策略 | --- | [CodeRAG-repo-onboarding.md](CodeRAG-repo-onboarding.md) |
| CodeRAG Repo-map Rerank（W3） | --- | [CodeRAG-repomap-rerank.md](CodeRAG-repomap-rerank.md) |
| CodeRAG A：代码感知 reranker 负结果 | --- | [CodeRAG-reranker-A.md](CodeRAG-reranker-A.md) |
| CodeRAG Sandbox（L7） | --- | [CodeRAG-sandbox.md](CodeRAG-sandbox.md) |
| CodeRAG 搜索引擎与索引加速调查报告 | --- | [CodeRAG-search-engine-tradeoffs.md](CodeRAG-search-engine-tradeoffs.md) |
| CodeRAG 版本元数据计划表（E0/E1） | --- | [CodeRAG-version-metadata-plan.md](CodeRAG-version-metadata-plan.md) |
| CodeRAG Zoekt Pilot 与 1M 架构 | --- | [CodeRAG-zoekt-1m.md](CodeRAG-zoekt-1m.md) |
| Codebase Intelligence 计划表 | --- | [Codebase-Intelligence-Plan.md](Codebase-Intelligence-Plan.md) |
| D1 Staging 运行手册 | --- | [D1-staging.md](D1-staging.md) |
| D2 一任务一 worktree + merge queue | --- | [D2-worktrees.md](D2-worktrees.md) |
| D3 契约级变更影响 | --- | [D3-impact.md](D3-impact.md) |
| D4 开发指标 | --- | [D4-metrics.md](D4-metrics.md) |
| DOI Versioning Policy | A published Zenodo record is immutable. Never overwrite a published DOI. | [DOI-Versioning.md](DOI-Versioning.md) |
| 数据所有权契约（M5a） | 日期：2026-11-27 | [Data-Ownership-Contract.md](Data-Ownership-Contract.md) |
| Development Model — Solo Lite | --- | [Development-Model-Solo-Lite.md](Development-Model-Solo-Lite.md) |
| Development Model v2 — Advanced（团队版备份） | --- | [Development-Model-v2-Advanced.md](Development-Model-v2-Advanced.md) |
| Development Model v2 | --- | [Development-Model-v2.md](Development-Model-v2.md) |
| 证据账本：四项决策表 | --- | [Evidence-Ledger-Decisions.md](Evidence-Ledger-Decisions.md) |
| 证据账本 Schema v1 | --- | [Evidence-Ledger-Schema.md](Evidence-Ledger-Schema.md) |
| 证据约束重写（v0） | --- | [Evidence-Rewrite.md](Evidence-Rewrite.md) |
| 治理拦截门禁计划表 | 日期：2026-11-27 | [Governance-Gates-Plan.md](Governance-Gates-Plan.md) |
| Guard Policy and Vocabulary Provenance | entities: Gene / Disease / Chemical / Variant | [Guard-Policy.md](Guard-Policy.md) |
| H5 Arbitration Workbench | H5 is the human evidence arbitration loop for a formal claim whose evidence | [H5-Arbitration-Workbench.md](H5-Arbitration-Workbench.md) |
| HITL Architecture v1 | 人和系统不是同一个权限层 | [HITL-Architecture-v1.md](HITL-Architecture-v1.md) |
| Harness 边界与 MCP 契约 | SCI-Pal 不整体改造为 Harness 基座 | [Harness-Boundary-and-MCP-Contract.md](Harness-Boundary-and-MCP-Contract.md) |
| Home Workbench Overview | / shows five live counters over existing read APIs: | [Home-Workbench.md](Home-Workbench.md) |
| Hypothesis Evidence Export | python scripts/exporthypothesisevidence.py | [Hypothesis-Evidence-Export.md](Hypothesis-Evidence-Export.md) |
| Hypothesis Versioning | hypotheses.currentversion -> pointer only | [Hypothesis-Versioning.md](Hypothesis-Versioning.md) |
| 大文件拆分分析（P3） | --- | [Large-File-Split-Analysis.md](Large-File-Split-Analysis.md) |
| 手稿润色 skill：端到端样例 | --- | [Manuscript-Polish-Example.md](Manuscript-Polish-Example.md) |
| Performance Baseline (draft) | A baseline is only valid with all of: | [Performance-Baseline.md](Performance-Baseline.md) |
| 插件契约（最小版） | --- | [Plugin-Contract.md](Plugin-Contract.md) |
| 预印本就绪清单 | --- | [Preprint-Readiness.md](Preprint-Readiness.md) |
| Project Workbench | /projects.html | [Project-Workbench.md](Project-Workbench.md) |
| ProposalApproved Event Assessment（M2b 预研） | 日期：2026-11-27 | [ProposalApproved-Event-Assessment.md](ProposalApproved-Event-Assessment.md) |
| Rule Ledger (S-01) | Last updated: 2026-12-03. | [RULE-LEDGER.md](RULE-LEDGER.md) |
| 研究与论文路线图 | --- | [Research-and-Paper-Roadmap.md](Research-and-Paper-Roadmap.md) |
| Review-Draft-Workbench | ﻿# Review Draft Workbench | [Review-Draft-Workbench.md](Review-Draft-Workbench.md) |
| 路由与数据流（含人的位置） | --- | [Routing-and-Data-Flow.md](Routing-and-Data-Flow.md) |
| Subsystem Boundaries | 1. One source of truth per data class. | [SUBSYSTEM-BOUNDARIES.md](SUBSYSTEM-BOUNDARIES.md) |
| Schema Migration Soak Plan | 日期：2026-11-27 | [Schema-Migration-Soak.md](Schema-Migration-Soak.md) |
| SciNet-lite 本地 pilot | --- | [SciNet-Lite-Pilot.md](SciNet-Lite-Pilot.md) |
| Scripts Boundary | The application base must not import scripts/; scripts are operator tools, not | [Scripts-Boundary.md](Scripts-Boundary.md) |
| Solo Lite 执行手册（新手版） | --- | [Solo-Lite-Execution-Guide.md](Solo-Lite-Execution-Guide.md) |
| Stock Module Overwrite Precheck | Highest-priority preflight before modifying code in this repository. | [Stock-Module-Precheck.md](Stock-Module-Precheck.md) |
| 系统治理设计表 1 | 主题：在 SDD / Falsify / CI 之上补充“存量业务能力感知”层 | [System-Governance-Design-Table-1.md](System-Governance-Design-Table-1.md) |
| 系统治理设计表 2 | 主题：SciPal Context Map 与依赖矩阵 | [System-Governance-Design-Table-2.md](System-Governance-Design-Table-2.md) |
| 系统治理预研计划表 | 目标 Review 不再直接 INSERT viewpointentries | [System-Governance-Pre-Research-Plan.md](System-Governance-Pre-Research-Plan.md) |
| SciPal 系统健康检查报告 | --- | [System-Health-Report-2026-11-17.md](System-Health-Report-2026-11-17.md) |
| 租户/CodeRAG 冻结登记表 | --- | [Tenant-Freeze-Register.md](Tenant-Freeze-Register.md) |
| Working vs Formal Scope | Working: explore, summarize, read code, collect support/oppose | [Working-Formal-Scope.md](Working-Formal-Scope.md) |
| cross-schema-write-exemptions | ﻿# R4 cross-schema write baseline | [cross-schema-write-exemptions.md](cross-schema-write-exemptions.md) |
| 领域所有权与公开契约 | --- | [domain-ownership.md](domain-ownership.md) |
| Binding Map (static declarations) | bindings: 612 | [binding-map.md](generated/binding-map.md) |
| Global Code Map | layers: 5 | [code-map.md](generated/code-map.md) |
| Import Map | modules: 584 | [import-map.md](generated/import-map.md) |
| Route Flow (static candidates) | routes: 367 | [route-flow.md](generated/route-flow.md) |
| Generated Route Manifest |  | [routes.md](generated/routes.md) |
| INSERT Idempotency Exemptions (H4) | Last updated: 2026-12-02. | [insert-idempotency-exemptions.md](insert-idempotency-exemptions.md) |
| Codebase Module Map | --- | [module-map.md](module-map.md) |
| Schema Sources | Last updated: 2026-12-01 (work order 4, H5). | [schema-sources.md](schema-sources.md) |
| Audit and Trace Retention | - traceevents is partitioned by month. | [audit-retention.md](../audit-retention.md) |
| Audit Convergence Assessment（M4b 预研） | 日期：2026-11-27 | [Audit-Convergence-Assessment-2026-11-27.md](../audits/Audit-Convergence-Assessment-2026-11-27.md) |
| Audit Events 回放报告 | public.auditevents 0 | [Audit-Replay-2026-11-29.md](../audits/Audit-Replay-2026-11-29.md) |
| P0 审计范围冻结 | 禁止： | [Audit-Scope-2026-11-29.md](../audits/Audit-Scope-2026-11-29.md) |
| Bio Agent 门禁 P0/P1/P2/P3 变更日志 | agentplugins/bio/ 插件根，当前仅 init | [Bio-Agent-Gate-2026-11-28.md](../audits/Bio-Agent-Gate-2026-11-28.md) |
| Claim Coverage Audit (2026-11-26) | Read-only snapshot of real claims before project-level release. | [Claim-Coverage-2026-11-26.md](../audits/Claim-Coverage-2026-11-26.md) |
| EvidenceRef Persistence Assessment（M3b 预研） | 日期：2026-11-27 | [EvidenceRef-Persistence-Assessment-2026-11-27.md](../audits/EvidenceRef-Persistence-Assessment-2026-11-27.md) |
| Full Test Baseline (2026-11-26) | Ran 1664 tests in 93.601s | [Full-Test-2026-11-26.md](../audits/Full-Test-2026-11-26.md) |
| Governance Closure Audit | 日期：2026-11-27 | [Governance-Closure-2026-11-27.md](../audits/Governance-Closure-2026-11-27.md) |
| HITL 超时语义 | waitinghuman 超时 -> reject | [HITL-Timeout-Semantics.md](../audits/HITL-Timeout-Semantics.md) |
| Authenticated HTTP Smoke — 2026-11-27 | app = createapp() | [HTTP-Smoke-2026-11-27.md](../audits/HTTP-Smoke-2026-11-27.md) |
| Harness 核心回路覆盖矩阵 | services/harness/baselines.py | [Harness-Coverage-Matrix.md](../audits/Harness-Coverage-Matrix.md) |
| Harness DSH Regression (Reference Vertical) | 日期：2026-11-28 | [Harness-DSH-Regression-2026-11-28.md](../audits/Harness-DSH-Regression-2026-11-28.md) |
| Soak Check — 2026-11-27 | legacy public.claimcards: legacyremoved (owner decision, backup taken) | [Soak-Check-2026-11-27.md](../audits/Soak-Check-2026-11-27.md) |
| SciPal 第三方架构审计表 | 方向正确 | [Third-Party-Architecture-Audit-2026-11-29.md](../audits/Third-Party-Architecture-Audit-2026-11-29.md) |
| W1.1 跨 schema 写入扫描报告 | findings: 32 | [W1.1-Cross-Schema-Writes.md](../audits/W1.1-Cross-Schema-Writes.md) |
| W1.2 Route SQL 收编清单 | route files with SQL: 7 | [W1.2-Route-SQL.md](../audits/W1.2-Route-SQL.md) |
| Zenodo Readiness Assessment (2026-11-26) | Artifact-level DOI: READY / already published | [Zenodo-Readiness-2026-11-26.md](../audits/Zenodo-Readiness-2026-11-26.md) |
| DOS-10 SELECT LIMIT 清点 | scripts/auditselectlimits.py 扫描 services/、routes/、builddb/ 的 SQL 字符串常量： | [dos10-select-limits.md](../audits/dos10-select-limits.md) |
| Capability Manifest | P1：只登记、只校验，不做语义阻断。 | [README.md](../capabilities/README.md) |
| Claim–Evidence 图（试点） | claims(claimid, paperid, sentenceid, claimtext, claimtype, createdat) | [claim-evidence.md](../claim-evidence.md) |
| Claim 试点反例标注 v1（AI 辅助，待人工复核） | --- | [claim-pilot-反例标注-01.md](../claim-pilot-反例标注-01.md) |
| Claim 试点在线入库 v1 | --- | [claim-pilot-在线入库-01.md](../claim-pilot-在线入库-01.md) |
| Claim 试点第一轮审讯记录（AI 预审） | --- | [claim-pilot-审讯记录-01.md](../claim-pilot-审讯记录-01.md) |
| Claim 试点语料扩展 v1 | --- | [claim-pilot-语料扩展-01.md](../claim-pilot-语料扩展-01.md) |
| Agent Plugin Contract | 让一个最小插件只读本文档就能对接 SciPal，不需要读核心源码。 | [agent-plugin-contract.md](../contracts/agent-plugin-contract.md) |
| Evidence Anchor Contract | sourcekind: literature | code | [evidence-anchor-contract.md](../contracts/evidence-anchor-contract.md) |
| Renderer Contract | canonical artifact = manifest + JSON payload + revisions | [renderer-contract.md](../contracts/renderer-contract.md) |
| ADR-B7: Trace Store | Current runtime traces are JSONL. That is useful as an ingest buffer but not a | [ADR-B7-trace-store.md](../decisions/ADR-B7-trace-store.md) |
| API Reference | --- | [API-Reference.md](../en/API-Reference.md) |
| SciPal Architecture | Humans set goals; Agents execute; SciPal keeps evidence and audit; | [Architecture.md](../en/Architecture.md) |
| Development Process | 1. One PR, one topic | [Development-Process.md](../en/Development-Process.md) |
| Engineering Governance Gates | A gate answers "may this have drifted" | [Engineering-Governance-Gates.md](../en/Engineering-Governance-Gates.md) |
| Module Handbook | apiserverfactory.py Flask app factory | [Module-Handbook.md](../en/Module-Handbook.md) |
| Developer Guide: Modules and Routes | Start with the module index | [Modules-and-Routes.md](../en/Modules-and-Routes.md) |
| SciPal Documentation (English) | English | 简体中文(../../README.zh-CN.md) | [README.md](../en/README.md) |
| Work Plan: Adaptive Retrieval and Literature Intelligence | 1. Generate one literature digest per week for every user with profiles enabled; | [Adaptive-Retrieval-and-Literature-Intelligence.md](../en/plans/Adaptive-Retrieval-and-Literature-Intelligence.md) |
| Work Plan: From "Review Generation" to an "Argument Workbench" | --- | [Argument-Workbench.md](../en/plans/Argument-Workbench.md) |
| Work Plan: DSH Integration and Plugins | DSH desktop/server | [DSH-Integration-and-Plugins.md](../en/plans/DSH-Integration-and-Plugins.md) |
| Work Plan: Discipline-Agnostic Core, Domain Packs, and Distribution | SciPal still contains HCC/biomedicine hardcoding: | [Domain-Packs-and-Distribution.md](../en/plans/Domain-Packs-and-Distribution.md) |
| Work Plan: Multi-User Support and Data Isolation | Lab scenario: | [Multi-User-and-Data-Isolation.md](../en/plans/Multi-User-and-Data-Isolation.md) |
| Work Plan: Plugin Ports and Comparative Benchmarking | --- | [Plugin-Ports-and-Benchmarks.md](../en/plans/Plugin-Ports-and-Benchmarks.md) |
| Work Plan: SQLite → PostgreSQL Migration | --- | [PostgreSQL-Migration.md](../en/plans/PostgreSQL-Migration.md) |
| Work Plan: Project Tracking and Experiment Records (ELN) | To be explicit: | [Project-Tracking-and-ELN.md](../en/plans/Project-Tracking-and-ELN.md) |
| S1.6 召回决策报告 | --- | [S1-decision.md](../experiments/S1-decision.md) |
| S1.5 失败分类 | --- | [S1-failure-taxonomy.md](../experiments/S1-failure-taxonomy.md) |
| S1.3 生产内部集基线 | --- | [S1-internal-baseline.md](../experiments/S1-internal-baseline.md) |
| S1 评测标签与 Gold Sentence 对齐审计 | --- | [S1-label-audit.md](../experiments/S1-label-audit.md) |
| S1.0 召回路径盘点 | --- | [S1-path-map.md](../experiments/S1-path-map.md) |
| S1.2 公共集基线 | --- | [S1-public-baseline.md](../experiments/S1-public-baseline.md) |
| S1.1 内部问题集 | --- | [S1-question-set.md](../experiments/S1-question-set.md) |
| S1 v1.1 标签修正 | --- | [S1-v1.1-labels.md](../experiments/S1-v1.1-labels.md) |
| S2.0 UnifiedRetriever 的 PG fallback | --- | [S2.0-unified-pg.md](../experiments/S2.0-unified-pg.md) |
| S2.1 Query Expansion 负结果 | --- | [S2.1-query-expansion.md](../experiments/S2.1-query-expansion.md) |
| S2.2 Section-aware Routing | --- | [S2.2-section-routing.md](../experiments/S2.2-section-routing.md) |
| S2.3 Paper-level Candidate Generation | --- | [S2.3-paper-candidates.md](../experiments/S2.3-paper-candidates.md) |
| S2.3b Paper Title/Abstract Embeddings | --- | [S2.3b-paper-vector.md](../experiments/S2.3b-paper-vector.md) |
| S2.3c Paper Candidate Fusion + Quota | --- | [S2.3c-paper-quota.md](../experiments/S2.3c-paper-quota.md) |
| S2.3d Separate Base/Paper Rerank | --- | [S2.3d-paper-quota-separate.md](../experiments/S2.3d-paper-quota-separate.md) |
| S3.A Paper → Sentence Selector | --- | [S3.A-paper-sentence-selector.md](../experiments/S3.A-paper-sentence-selector.md) |
| S3.B 数据/索引质量审计 | --- | [S3.B-index-quality.md](../experiments/S3.B-index-quality.md) |
| S3.C 产品收口 | --- | [S3.C-product-closeout.md](../experiments/S3.C-product-closeout.md) |
| S3.D 在线检索 opt-in + 日预算 | --- | [S3.D-online-optin-budget.md](../experiments/S3.D-online-optin-budget.md) |
| S3.E QA / Unified 性能 | --- | [S3.E-qa-performance.md](../experiments/S3.E-qa-performance.md) |
| S3.F QA 答案路径对齐 | --- | [S3.F-qa-answer-path.md](../experiments/S3.F-qa-answer-path.md) |
| 架构守卫使用说明 | ARCHITECTURE.json 描述：路由表 / 蓝图 / 数据层 | [guards.md](../guards.md) |
| Mutation Drill (C-05) | Quarterly exercise of the detection net itself. | [MUTATION-DRILL.md](../incidents/MUTATION-DRILL.md) |
| Drill 2026-12-04 — C-01 route existence | Scenario: D1-contract-field-type variant (route existence). | [2026-12-04-c01.md](../incidents/drills/2026-12-04-c01.md) |
| 推荐阅读计划表 | 第一阶段只读 4 本： | [READING-PLAN.md](../learning/READING-PLAN.md) |
| 最终验收报告 | --- | [Final-acceptance.md](../operations/Final-acceptance.md) |
| DSH Version Lock and Bridge Gate | DSH: 24.21.0 | [DSH-version-lock.md](../ops/DSH-version-lock.md) |
| Agent Worker Daemon | powershell -ExecutionPolicy Bypass -File scripts/installagentworker.ps1 -Start | [agent-worker.md](../ops/agent-worker.md) |
| Artifact Payload Store | scipalartifacts | [artifact-store.md](../ops/artifact-store.md) |
| 审计链校验 | 统一审计表 public.auditevents 采用 append-only + HMAC 链。 | [audit-chain.md](../ops/audit-chain.md) |
| dependency-lock | ﻿# 依赖 lock | [dependency-lock.md](../ops/dependency-lock.md) |
| HITL Retention | HITL decisions are responsibility records, not trace logs. They must not be | [hitl-retention.md](../ops/hitl-retention.md) |
| 管理员口令轮换 | scripts/rotateadminpassword.py 用于轮换单个租户用户的口令。 | [password-rotation.md](../ops/password-rotation.md) |
| pdfjs-viewer | ﻿# pdf.js viewer | [pdfjs-viewer.md](../ops/pdfjs-viewer.md) |
| Sandbox Provenance | A code execution result must be traceable to: | [sandbox-provenance.md](../ops/sandbox-provenance.md) |
| Schema Parity Guard | SCIPALTENANTPILOT routes claim writes to libwsdefault. A migration that | [schema-parity.md](../ops/schema-parity.md) |
| Test Database Isolation | The full unittest suite must not run against the production DSN: | [test-database.md](../ops/test-database.md) |
| Trace Store Operations | database: scipaltrace | [trace-store.md](../ops/trace-store.md) |
| 预印本 Artifact 说明 | --- | [Artifact-Release.md](../papers/Artifact-Release.md) |
| 负结果索引 | --- | [Negative-Results-Index.md](../papers/Negative-Results-Index.md) |
| Refactor: legacy claim ticket write path | OVERWRITEALLOW | [refactor-arbitration.md](../refactor-arbitration.md) |
| refactor-audit-union | ﻿# 审计面板 UNION ALL 重构 | [refactor-audit-union.md](../refactor-audit-union.md) |
| Refactor: ClaimSnapshotPort | OVERWRITEALLOW | [refactor-claim-snapshot-port.md](../refactor-claim-snapshot-port.md) |
| Refactor: Claims schema move | OVERWRITEALLOW | [refactor-claims-schema-move.md](../refactor-claims-schema-move.md) |
| Project Release Process | git-tracked files only | [Project-Release-Process.md](../releases/Project-Release-Process.md) |
| SciPal V33.96 — Research Preview | Project DOI: 10.5281/zenodo.24546120 | [Project-V33.96.md](../releases/Project-V33.96.md) |
| VERSION-MAP | ﻿# 版本轨说明 | [VERSION-MAP.md](../releases/VERSION-MAP.md) |
| v0.1.3-research-preview | 这一次发布把“可审计”从文档约束推进到可执行契约： | [v0.1.3.md](../releases/v0.1.3.md) |
| v0.1.4-research-preview | 这一版把“单用户假说工作台”和“可审计证据链”接起来： | [v0.1.4.md](../releases/v0.1.4.md) |
| v0.1.5-research-preview | SCIPALTENANTPILOT 开启 claims 时，claim 写入走 libwsdefault schema。 | [v0.1.5.md](../releases/v0.1.5.md) |
| research.db 读路径盘点 | --- | [research.db读路径盘点.md](../research.db读路径盘点.md) |
| DSH × SciPal Boundary Pre-Research Report | Current decision: | [DSH-SciPal-boundary-pre-study.md](../research/DSH-SciPal-boundary-pre-study.md) |
| scipal-guard 质量评估 | 场景 B 的 3 个 unknown 全部是人为编造，没有把真基因误判；场景 C 里 CRISPR、Western blot、qPCR、flow cytometry 没有被判 unknown。 | [scipal-guard-评估.md](../scipal-guard-评估.md) |
| SDD Acceptance Traceability Matrix | These are not separate spec rules, but they guard the approval and exception model: | [ACCEPTANCE-MATRIX.md](../sdd/ACCEPTANCE-MATRIX.md) |
| SDD Backlog | status: OPEN | [BACKLOG.md](../sdd/BACKLOG.md) |
| SDD Change Classes | Mixed PRs take the highest class that applies. | [CHANGE-CLASSES.md](../sdd/CHANGE-CLASSES.md) |
| Change Risk Plan | TODO not started | [CHANGE-RISK-PLAN.md](../sdd/CHANGE-RISK-PLAN.md) |
| Generated Rules Checklist | - 0. 四条红线 | [CHECKLIST.generated.md](../sdd/CHECKLIST.generated.md) |
| SciPal SDD 改代码检查表 | - 我只做一个主题 | [CHECKLIST.md](../sdd/CHECKLIST.md) |
| CI Map (2026-12-04) | Three heavy self-hosted jobs (arch-guard 26 steps, pr tests, sdd-falsify) run | [CI-MAP.md](../sdd/CI-MAP.md) |
| Flaky Test Report (stage 1) | - scripts/runtests.py --results artifacts/test-results.json records every | [FLAKY.md](../sdd/FLAKY.md) |
| Governance Exceptions | This file records process exceptions that cannot be repaired retroactively. | [GOVERNANCE-EXCEPTIONS.md](../sdd/GOVERNANCE-EXCEPTIONS.md) |
| HITL Invariants — C-03 status | Source: contract/hitl.spec.json (normative). | [INVARIANTS.md](../sdd/INVARIANTS.md) |
| Conditional Merge Gate | 批准合并；条件：head SHA <sha>，全绿 | [MERGE-GATE.md](../sdd/MERGE-GATE.md) |
| SciPal SDD 一页说明 | SciPal 用一套“先写清什么算完成，再让机器检查，最后人工批准”的流程改代码。 | [QUICKSTART.md](../sdd/QUICKSTART.md) |
| SDD 文档入口 | QUICKSTART.md(QUICKSTART.md) — 一页，约 3 分钟。 | [README.md](../sdd/README.md) |
| SciPal SDD Development Guide | SciPal uses Spec-Driven Development (SDD) with a human approval loop: | [SDD-DEVELOPMENT.md](../sdd/SDD-DEVELOPMENT.md) |
| SDD-Pipeline-Falsify 自检子系统 | 归属：元治理层（高于业务层，但不替代人工审批） | [SDD-Pipeline-Falsify.md](../sdd/SDD-Pipeline-Falsify.md) |
| TEST-GAPS | ﻿# 测试空洞清单（DOC-05） | [TEST-GAPS.md](../sdd/TEST-GAPS.md) |
| TEST-STRATEGY | ﻿# 测试策略：SQLite fakes 与真实 PG 通道 | [TEST-STRATEGY.md](../sdd/TEST-STRATEGY.md) |
| S4 红队式发布审计 | --- | [S4-red-team-audit.md](../security/S4-red-team-audit.md) |
| Dependency Audit | Weekly pip-audit run over requirements.txt. | [dependency-audit.md](../security/dependency-audit.md) |
| Imports UI E2E Checklist | 1. Start SciPal API | [IMPORTS-UI-E2E.md](../testing/IMPORTS-UI-E2E.md) |
| Second Real Claim Validation — dTACE-HAIC | Date: 2026-11-26 | [Second-Claim-DTACE.md](../validation/Second-Claim-DTACE.md) |
| 事故报告：测试建库误删主库表 | --- | [事故报告-主库误删-20261110.md](../事故报告-主库误删-20261110.md) |
| 决策：Build 阶段与 Outbox 策略 | 运行时写路径已基本 PG-first，但 papers/sections/paragraphs/sentences 的 outbox trigger 仍保留。 | [决策-Build时Outbox策略.md](../决策-Build时Outbox策略.md) |
| 决策：Outbox 最终范围 | triggers 27 | [决策-Outbox最终范围.md](../决策-Outbox最终范围.md) |
| SciPal 协作规范 | --- | [协作规范.md](../协作规范.md) |
| 方法 | services/search/sentenceroles.py： | [句子角色选句实验.md](../句子角色选句实验.md) |
| 召回架构原型：Sentence Window Hybrid | --- | [召回架构-SentenceWindow设计.md](../召回架构-SentenceWindow设计.md) |
| 召回架构：智能逻辑滑窗 | --- | [召回架构-逻辑滑窗.md](../召回架构-逻辑滑窗.md) |
| 可信度：撤稿标记与 Prompt Injection 防护 | paperflags( | [可信度-撤稿与注入.md](../可信度-撤稿与注入.md) |
| 状态图例 | --- | [可选项与用户配置.md](../可选项与用户配置.md) |
| 1. 结论 | 在建立向量索引前，原先没有段落级审查。 | [向量索引污染审查.md](../向量索引污染审查.md) |
| 工作总结 — 2026-11-02 | This is the durable summary of the engineering work completed up to this point, | [工作总结-2026-11-02.md](../工作总结-2026-11-02.md) |
| 工程治理门禁规范 | English: Engineering Governance Gates(en/Engineering-Governance-Gates.md) | [工程治理门禁规范.md](../工程治理门禁规范.md) |
| 开发-模块手册 | English: Module Handbook(en/Module-Handbook.md) | [开发-模块手册.md](../开发-模块手册.md) |
| 开发流程规范 | English: Development Process(en/Development-Process.md) | [开发流程规范.md](../开发流程规范.md) |
| 异步「下载 + 入库 + 向量化」设计 | --- | [异步入库-下载与向量化.md](../异步入库-下载与向量化.md) |
| 引用意图（citation intent） | sentencelinks 新增： | [引用意图.md](../引用意图.md) |
| 完整 evidence 请求耗时 Profile | 完整请求不是 PG FTS 慢 | [性能-profile-evidence.md](../性能-profile-evidence.md) |
| 接口文档 | --- | [接口明细.md](../接口明细.md) |
| 摘要层（RAPTOR 精简版） | summaries( | [摘要层-RAPTOR精简版.md](../摘要层-RAPTOR精简版.md) |
| Data Issue: Sentence IDs Differ Between SQLite and PostgreSQL | gold sentence total 65 | [数据-句子ID不一致.md](../数据-句子ID不一致.md) |
| 数据层雏形评估 | --- | [数据层雏形评估.md](../数据层雏形评估.md) |
| 1 万篇抽样方案与容量清单 | --- | [数据扩容-1万篇抽样与容量.md](../数据扩容-1万篇抽样与容量.md) |
| 文献源与 JATS 结构化导入 | XML 的结构是权威的：<sec> 嵌套、<ref-list>、<fig>、<table-wrap>、 | [文献源-JATS与外部源.md](../文献源-JATS与外部源.md) |
| Base 镜像策略 | scipal-base:py312 f301ba576744 | [架构-Base镜像策略.md](../架构-Base镜像策略.md) |
| Build / Ingest 脚本盘点 | services/search/europepmc.py | [架构-Build脚本盘点.md](../架构-Build脚本盘点.md) |
| Papers 相关 Outbox 阻塞 | papers | [架构-Outbox-Papers阻塞.md](../架构-Outbox-Papers阻塞.md) |
| Outbox 收口状态 | watch 表： | [架构-Outbox收口状态.md](../架构-Outbox收口状态.md) |
| SciPal PostgreSQL 单栈架构（G2 决策） | pgvector 是目标主引擎 | [架构-PG单栈架构.md](../架构-PG单栈架构.md) |
| 架构耦合检测规则 | --- | [架构耦合检测规则.md](../架构耦合检测规则.md) |
| SciPal 架构说明 | English: Architecture(en/Architecture.md) | [架构说明.md](../架构说明.md) |
| HybridSearch + Rerank: 20-Query Evaluation | HybridSearch candidate path: vector + FTS5 + RRF | [检索-HybridSearch-Rerank-20query.md](../检索-HybridSearch-Rerank-20query.md) |
| Sentence-Level Retrieval Evaluation | paragraph baseline : SQLite paragraphsfts, top 300 paragraphs | [检索-Sentence-Level-评估.md](../检索-Sentence-Level-评估.md) |
| HybridSearch Recall Loss: Missing `paper_id` | HybridSearch.vectorsearch() returned: | [检索-修复HybridSearch丢失paper_id.md](../检索-修复HybridSearch丢失paper_id.md) |
| 检索评估：向量补全后（2026-11-03） | questions 96 | [检索-向量补全后评估-2026-11-03.md](../检索-向量补全后评估-2026-11-03.md) |
| 文档级偏置与冗余：社区方案调研 | 论文/项目不会把“同一文档多段命中”当成优点。 | [检索-文档级偏置方案调研.md](../检索-文档级偏置方案调研.md) |
| 段-句双权重重排：实验设计（暂缓实施） | 在 paragraph FTS 已经给出强基线的前提下，加入一个小权重句子信号，能否提升句子级证据命中，同时不损失论文级排序和 3s SLO？ | [检索-段句双权重实验设计.md](../检索-段句双权重实验设计.md) |
| Retrieval Near-Duplicate Suppression | services/search/dedup.py: | [检索-近重复抑制.md](../检索-近重复抑制.md) |
| 检索优化：社区与论文方案调研 | 当前不需要马上上 Elasticsearch/Milvus。 | [检索优化-社区方案调研.md](../检索优化-社区方案调研.md) |
| SciPal 检索实验报告 | --- | [检索实验报告-2026-11-07.md](../检索实验报告-2026-11-07.md) |
| HybridSearch 20-query Baseline | Raw: | [检索评估-HybridSearch-20query.md](../检索评估-HybridSearch-20query.md) |
| SciPal 状态与阈值（2026-11-03） | --- | [状态与阈值-2026-11-03.md](../状态与阈值-2026-11-03.md) |
| 硬件资源与 PG 调优 | CPU Intel Xeon E5-2673 v3 | [硬件资源与PG调优.md](../硬件资源与PG调优.md) |
| 1. 表 | reviewprojects(projectid, owner, name, fieldtext, picojson, createdat) | [系统综述工作流.md](../系统综述工作流.md) |
| 生信代码 RAG 计划：补充建议书 | --- | [补充-生信代码RAG-DSH原生检索.md](../补充-生信代码RAG-DSH原生检索.md) |
| 许可证说明（AGPL-3.0-only） | SPDX-License-Identifier: AGPL-3.0-only | [许可证说明.md](../许可证说明.md) |
| SciPal Paper → Code → Replication 主动科研工作流 v1 | --- | [设计-Paper-to-Code与主动科研工作流-v1.md](../设计-Paper-to-Code与主动科研工作流-v1.md) |
| PostgreSQL Write Path Productionization | --- | [设计-PostgreSQL写路径生产化.md](../设计-PostgreSQL写路径生产化.md) |
| SciPal RAG 控制面设计 v1 | --- | [设计-RAG控制面-v1.md](../设计-RAG控制面-v1.md) |
| SciPal RAG 控制面与科研追溯方案 v1 | --- | [设计-SciPal-RAG控制面与科研追溯-v1.md](../设计-SciPal-RAG控制面与科研追溯-v1.md) |
| SciPal Paper 单篇论文分析插件设计 v1 | --- | [设计-scipal-paper-单篇论文分析插件-v1.md](../设计-scipal-paper-单篇论文分析插件-v1.md) |
| Retrieval SLO and Redundancy Control Design | --- | [设计-检索SLO与冗余控制.md](../设计-检索SLO与冗余控制.md) |
| 证据落地校验（Grounding） | services/qa/grounding.py： | [证据落地校验.md](../证据落地校验.md) |
| 领域标签与覆盖评估：开源方案调查报告 | --- | [调研-领域标签与覆盖评估.md](../调研-领域标签与覆盖评估.md) |
| 跨平台路径体检报告 | --- | [跨平台路径体检报告.md](../跨平台路径体检报告.md) |
| DOI 重复组软去重 | 保留两版解析 | [软去重-DOI重复组.md](../软去重-DOI重复组.md) |
| 部署记录：Preflight 入库审计（2026-11-03） | 生产已部署 preflight 预入库审计 | [部署-2026-11-03-Preflight.md](../部署-2026-11-03-Preflight.md) |
| 独立重建库：COPY 级 XML 导入 | --- | [重建库-COPY导入.md](../重建库-COPY导入.md) |
| 项目简介（可直接复制） | 备用版本： | [项目简介.md](../项目简介.md) |
