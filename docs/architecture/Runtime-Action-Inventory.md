# Runtime Action Inventory

事实源：`docs/architecture/runtime-action-inventory.json`。

范围：

```text
已接受/已实现的 agent task、runner、Agent、插件端口；
Operation retry/cancel 控制动作；
尚未接入的 ELN/LIMS/湿实验。
治理审批接口不在这里重复，保持在 docs/capabilities/manifest.yaml。
```

## 1. 分类规则

```text
read_only            不写外部状态，可重试
idempotent_write     可重复写入，按 key/幂等状态复用
external_side_effect 外部调度/站点提交，unknown_outcome 不自动重试
irreversible         物理或不可逆动作，永不自动重试
unknown              尚未声明/尚未接入；不自动重试
```

## 2. 当前动作

| Action | Kind | Status | Effect | Idempotency | Retry |
|---|---|---|---|---|---|
| `agent.paper_analysis` | agent_task | implemented | read_only | none | auto_by_error_class |
| `agent.code_rag` | agent_task | implemented | idempotent_write | keyed | auto_by_error_class |
| `agent.hypothesis_collect` | agent_task | implemented | idempotent_write | keyed | auto_by_error_class |
| `agent.plugin_run` | agent_task | implemented | unknown | none | no_auto_retry_unknown |
| `agent.plugin_dag` | agent_task | implemented | unknown | none | no_auto_retry_unknown |
| `agent.agent_loop` | agent_task | implemented | unknown | none | no_auto_retry_unknown |
| `agent.agent_async` | agent_task | implemented | unknown | none | no_auto_retry_unknown |
| `agent.agent_async_result` | agent_task | implemented | unknown | none | no_auto_retry_unknown |
| `agent.reference_clustering` | agent | reference | read_only | none | auto_by_error_class |
| `bio.fixture` | runner | implemented | read_only | keyed | auto_by_error_class |
| `bio.nextflow` | runner | implemented | idempotent_write | keyed | auto_by_error_class |
| `bio.entrypoint` | runner | implemented | idempotent_write | keyed | auto_by_error_class |
| `bio.scanpy_local` | runner | implemented | idempotent_write | keyed | auto_by_error_class |
| `bio.scanpy_hpc_step` | runner | implemented | external_side_effect | keyed | no_auto_retry_unknown |
| `bio.scanpy_site_step` | runner | implemented | external_side_effect | keyed | no_auto_retry_unknown |
| `bio.hpc_submit` | runner | implemented | external_side_effect | keyed | no_auto_retry_unknown |
| `bio.site_job` | runner | implemented | external_side_effect | keyed | no_auto_retry_unknown |
| `plugin.claim_verifier` | plugin_port | implemented | read_only | none | auto_by_error_class |
| `plugin.retriever` | plugin_port | implemented | read_only | none | auto_by_error_class |
| `plugin.echo` | plugin_port | implemented | read_only | none | auto_by_error_class |
| `plugin.bayes_lab` | plugin | implemented | idempotent_write | none | auto_by_error_class |
| `plugin.citation_integrity` | plugin | implemented | read_only | none | auto_by_error_class |
| `plugin.data_sandbox` | plugin | implemented | idempotent_write | none | auto_by_error_class |
| `external.eln` | external_system | not_integrated | irreversible | unknown | never |
| `external.lims` | external_system | not_integrated | irreversible | unknown | never |
| `external.wet_lab` | external_system | not_integrated | irreversible | unknown | never |
| `operation.retry` | operation_control | control | idempotent_write | keyed | never |
| `operation.cancel` | operation_control | control | idempotent_write | keyed | never |

完整字段（receipt schema、cancel、compensation、source files）见 JSON 事实源。

## 3. 明确未关闭项

```text
PluginManifest 已补 effect_class / idempotency / cancel / compensation 字段；
YAML 与 TOML 现有插件清单均已显式声明。

agent.literature_review 与 agent.evidence_check 已从 API accepted 集合移除，
当前会明确返回 unsupported task type；等实现 worker 分支后再重新接收。

ELN / LIMS / wet_lab 未接入，标记 irreversible + never retry。
```

## 4. 校验

```bash
python -m unittest tests.test_runtime_action_inventory
```

校验会检查必填字段、枚举值、任务类型覆盖、未接入动作与 unknown/irreversible 的 retry 约束。
