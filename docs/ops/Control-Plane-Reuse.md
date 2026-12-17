# Control Plane Reuse（P0.13）

Personal 版继续复用现有控制面，**不新增第二套 queue / gateway / ledger / audit**。

## 复用矩阵

| 域 | Canonical 模块 | 边界 |
|---|---|---|
| queue | `routes/agent_tasks.py`、`services/scheduler/worker.py`、`services/imports/queue.py`、`services/audit/queue.py` | 任务队列、导入队列、审计队列各司其职，不新建泛化 job 表 |
| gateway | `services/rag_control/gateway.py`、`services/llm/model_gateway.py` | RAG gateway 负责检索证据路由；ModelGateway 负责模型外发策略 |
| ledger | `services/rag_control/ledger.py`、`services/audit/evidence_ledger.py`、`services/audit/ledger_store.py` | RAG 证据账本与审计账本不合并、不复制 |
| audit | `services/governance/audit.py`、`services/audit/chain.py`、`services/audit/queue.py`、`services/audit/outbox.py` | 统一 `AuditEvent` + HMAC chain，不新增第二套审计 |
| HITL | `services/scheduler/hitl.py`、`services/security/human_action.py` | decision 写入 `agent_task_decisions`；human gate 不复制 |
| BioRun | `services/runtime/bio_runner.py`、`services/runtime/bio_workflow.py`、`services/runtime/bio_steps.py`、`services/runtime/bio_validation.py` | 复用 BioRun/step/validation 记录 |
| scheduler | `services/scheduler/worker.py`、`services/scheduler/task_trace.py`、`services/runtime/operations.py`、`services/runtime/run_worker.py` | 任务、attempt、operation/receipt 复用现有运行态与持久化 |

## 检查

```bash
python scripts/control_plane_reuse_check.py
```

输出：

```text
ok: true
components: queue/gateway/ledger/audit/hitl/bio_run/scheduler
missing: {}
```

## 新增组件的约束

```text
需要队列：落到 agent_tasks / imports queue / audit queue 之一
需要模型调用：必须经 ModelGateway
需要证据账本：落到 rag_control ledger / evidence ledger
需要审计：落到 services.governance.audit + AuditEvent
需要人工 gate：落到 scheduler HITL + agent_task_decisions
需要 BioRun：落到 runtime bio_runner / bio_workflow
不得新增第二套并行 queue / gateway / ledger / audit
```
