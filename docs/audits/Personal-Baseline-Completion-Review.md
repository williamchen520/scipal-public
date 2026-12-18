# Personal Edition Baseline — Completion Review

> 日期：2026-12-18
> Baseline tag：`personal-baseline-2026-12-18` → `7fcb834e`
> Review scope：P0.1–P0.23、P1.1–P1.3、P2.1–P2.4

## 结论

```text
按“Personal baseline = 协议/模块完成 + 离线验证 + 文档 + 可复现 tag”：
  基本完成。

按“所有能力都接入真实生产调用路径”：
  没有全部完成。
```

这次 baseline 的主要价值是把 Personal 版的边界、控制面、插件模型、审计、备份、运行手册和恢复路径固定下来；它**不是**一份“所有运行时都已端到端接线”的声明。

## 已完成且已接入的部分

```text
P0.1–P0.3  portability / config template / bootstrap doctor / offline smoke
P0.4       公开 echo demo + PBMC3K workflow contract 检查（未实际跑 PBMC3K）
P0.7       干净 export smoke（不含 PostgreSQL / 真实模型）
P0.8       YAML/TOML PluginManifest 字段与注册发现
P0.14–P0.17 任务类型 / correlation / 术语 / ModelGateway 生产调用点
P0.19      agent_task_decisions.personal_self_approval 持久化 + human gate
P0.21–P0.23 effect metadata / operation attempt-receipt / retry 分类
P1.1       agent_task.approve 的 owner 自批 allowlist 与 agent 拒绝
P1.3       PostgreSQL-only backup/restore 脚本、manifest、摘要校验
P2.2       Personal Owner / Maintainer UI 文案
P2.3       Personal Runbook
P2.4       baseline tag + release note

Post-baseline wiring completed:
  plugin model_binding -> claim-verifier-nli adapter
  HITL decision -> AuditEvent append_audit
  ModelGateway raw identifier-field guard
  code_health -> code_revalidations freshness
  plugin_run agent task -> PluginRunner audit_sink -> audit_events
  plugin_dag agent task -> Orchestrator.run_dag -> plugin AuditEvents
  agent_loop agent task -> BoundedAgentLoop (reference_clustering)
  agent_async task -> DurableAsyncResultInbox -> callback resume
  reference_clustering async producer script -> agent_async_result task
  generic build_agent_registry() shared by worker and producer
  bio_fixture non-reference Agent adapter (FixtureBioRunner, synthetic)
  scanpy_step non-reference Agent adapter (fixed Scanpy step, requires scanpy env)
  scanpy_workflow non-reference Agent adapter (fixed PBMC3K contract, gates via approved_nodes)
  real Scanpy workflow smoke on synthetic h5ad (scanpy 1.12.6)
  real PBMC3K dataset workflow smoke (2700 x 32738 -> 2638 x 1838)
  persistent BioRun/BioStep registry smoke (9 steps, 9 checkpoints, run completed, 1 event)
  real Scanpy PBMC3K through persistent BioStepRegistry (9 steps, 9 checkpoints, 1 event)
  real Scanpy PBMC3K + persisted review_after gate approvals (3 reviews)
  persisted approve_before gate smoke (qc awaiting -> approve -> completed)
  real Scanpy worker end-to-end (queue -> 3 review_after gates -> completed)
  Scanpy worker daemon start/install scripts (Windows Scheduled Task)
  BioCode capability contract + local CodeRAG provider (proposal only)
  code-implementation execute route requires human action token
  CodeProposal -> CodeWorkspace candidate derivation (test_status=not_run)
  HMAC-signed sandbox result updates derivation test_status
  direct create_derivation rejects caller-supplied passed/failed
  ToolRelease creation requires human action + attested derivation test evidence
  ToolRelease draft creation freezes the reviewed derivation
  effective parameter extraction from Python/Nextflow code
  R/shell/YAML/Snakemake effective parameter extraction
  optional DSH ACP v1 stdio code-authoring provider
  CodeProposal carries effective/critical/hidden parameter metadata
  code capability golden tasks for parameter and proposal contracts
  CodeAuthor propose_tests surface
  DSH ACP transport smoke (model auth missing)
  worker install schtasks.exe fallback attempted + HKCU Run fallback verified
  real PostgreSQL 16 restore drill (Docker, encrypted backup, digest verified)
  100k rows/table PostgreSQL restore scale drill
  concurrent two-target PostgreSQL restore drill (50k rows/table)
  1M rows/table PostgreSQL restore drill
  schedule_code_revalidation.py -> local HEAD check -> fresh/stale
```

## 已实现但尚未完全接入生产路径的部分

| 项 | 已完成 | 尚未接线 / 边界 |
|---|---|---|
| P0.5 / P0.11 插件模型绑定 | manifest `model_binding`、`create_plugin_gateway`、三插件隔离 smoke；`claim-verifier-nli` 已通过 `PluginRegistry.bind_manifest` 使用 per-plugin gateway | 无 binding 时仍保留 `create_llm_client()` fallback；未来新增 LLM adapter 需实现同一 `bind_manifest` hook |
| P0.6 插件审计 | `PluginRunner` 可选 `audit_sink`；新增 `plugin_run` 生产 agent task，worker 中 audit_sink 写 `audit_events` | 默认 Runner 仍只写 JSONL；只有 `plugin_run` 任务路径自动 append audit，其他调用方需显式传 sink |
| P0.9 Orchestrator | 确定性 DAG、capability 路由、超时、失败隔离；新增 `plugin_dag` 生产 agent task，worker 调用 Orchestrator 并写插件审计 | DAG 节点插件 effect 仍由 manifest 决定；`plugin_dag` 任务自身 effect_class=unknown/no auto retry |
| P0.10 跨插件 Evidence/Audit | orchestrator 共享 correlation、evidence_refs、human_gate 元数据 | evidence_refs 仍是调用方传入的 metadata；没有和 Evidence 表/账本写入统一 |
| P0.12 Bounded loop | `BoundedAgentLoop` 已接 `agent_loop`；`agent_async` + `agent_async_jobs` 持久化 inbox + `agent_async_result` 回调 task；producer/worker 共用 registry；内置 reference_clustering + bio_fixture + scanpy_step + scanpy_workflow + sequence_qc + bed_stats；`sequence_qc` 覆盖 root-scoped FASTA/FASTQ QC，`bed_stats` 覆盖 root-scoped BED interval QC；`scanpy_workflow` 已在 scanpy 1.12.6 上跑通 synthetic h5ad 与真实 PBMC3K；真实 PBMC3K + ScanpyLocalRunner 已在 BioStepRegistry/ScanpyRunCoordinator 上完成 review_after gate 审批（3 条 review）并完成 9 steps/9 checkpoints；approve_before gate 也在持久化 registry 上通过；`scanpy_worker` 已跑通队列 -> 3 个 review_after gate -> completed（9 steps/9 checkpoints/3 reviews）；已提供 Windows 计划任务 start/install 脚本；`schtasks.exe` fallback 与 HKCU Run fallback 已实测；BioCode capability contract 与本地 CodeRAG provider 已落地（仅 proposal） | 使用最小 schema；worker smoke 用本地手工审批循环；当前环境 cmdlet 不可用、schtasks 返回 Access denied，实际 Task Scheduler 安装需可用权限的 Windows 环境；approve_before 用 fake runner；BioCode 尚未接入 CodeWorkspace/sandbox/test/review/promotion；生信 Agent 覆盖仍有限；delegation 仅一次显式 delegate |
| P0.18 Pseudonymization | keyed pseudonym、MappingVault、allowlist、`ModelGateway.chat_record`；普通 chat/chat_json 拒绝 identifier 字段名；配置 `SCIPAL_PSEUDONYM_KEY` 后 ModelGateway 自动替换 system/user prompt 中 identifier-like token；支持 `SCIPAL_PSEUDONYM_TEXT_PATTERN` 自定义正则与 `SCIPAL_PSEUDONYM_KNOWN_IDS` JSON 精确 ID 列表 | 自由文本识别仍是正则/启发式 + 可配置 known-list，不是完整 DLP；未知无前缀 ID 仍需配置或调用方 `chat_record` |
| P0.19 / P1.1 self-approval 审计 | `hitl.decide` 在同一事务 append AuditEvent；self-approval 用 `self_approval_event`，普通 decision 用 human_decision event；agent actor 在服务层拒绝 | allowlist 目前只有 `agent_task.approve`，Bio gates 未接入 |
| P1.2 DSH plugin loop | 巡检器规则 patch + tests + candidate JSON | candidate 仍是仓库 JSON 记录，不是运行时 ToolRelease |
| P1.3 备份恢复 | PG-only 脚本、加密、config、摘要校验；真实 PostgreSQL 16 restore drill 已通过（Docker，pg_dump/pg_restore 16，独立目标库，3 张表 digest 相等）；1M 行/表演练 backup 28.58s / restore 28.91s；两个独立目标库并发 restore 50k 行/表均通过；客户端/服务端 major 不一致时 fail closed | 演练使用 synthetic 表，不是完整生产数据集/生产并发负载；宿主仍无 pg 工具 |
| P2.1 code freshness | `code_revalidations` 表、`code_freshness.py`、`code_health.py` 读取 latest revalidation；fresh 覆盖 created_at 过期，stale 报 freshness:stale；`schedule_code_revalidation.py --loop` 对本地 git HEAD 自动标记 fresh/stale | 远程/非 git source 会跳过，需要云侧重新拉取或人工确认；没有自动 reindex |
| P0.4 public demo | 离线 echo demo + PBMC3K contract | 未实际运行 Scanpy PBMC3K |

## 设计一致性判断

```text
架构边界：符合
  - Personal 只依赖 PostgreSQL，不为备份/启动引入 SQLite fallback
  - DSH 是可选外部 agent runtime，不是运行时依赖
  - Human 拥有最终决定；Agent 不能自批
  - ModelGateway 是 egress 边界

协议/模块完成度：高
  - 每个 baseline 项有脚本/模块、测试和文档
  - tag 可复现，clean smoke 可离线执行

生产接线完成度：中等
  - Orchestrator / bounded loop / pseudonymization free-text / real PG restore
    仍有“模块已写、调用点未全部接”的缺口
```

## 建议的后续工作（按优先级）

```text
1. 把 chat_record / Pseudonymizer 接入所有模型输入路径，补端到端测试
2. 扩展 self-approval allowlist 到 Bio gates
3. 用真实 PostgreSQL 做一次 pg_restore 演练
4. 在可用 Task Scheduler 的 Windows 环境验证安装，并实现更广的生信 Agent 覆盖面
```

## 基线证据

```text
tag: personal-baseline-2026-12-18
target: 7fcb834e
release note: docs/releases/Personal-Baseline-2026-12-18.md
test baseline after test-hygiene PR #1767:
  2600 tests, 0 failures, 0 errors, 68 skipped
```

test-hygiene PR #1767 在 tag 之后合并，用于把本机测试基线从 `1 failure + 8 errors` 清理为全绿；baseline tag 本身仍指向 `7fcb834e`。
