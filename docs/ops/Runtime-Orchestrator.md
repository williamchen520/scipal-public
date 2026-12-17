# Runtime Orchestrator / Invoker（P0.9）

`services.runtime.orchestrator` 提供不依赖 DSH 的确定性插件编排：

```text
PluginRegistry
  -> capability / plugin_id 路由
  -> 确定性 DAG 拓扑排序
  -> PluginInvocation / PluginResult
  -> PluginRunner（本地 in-process）
  -> AuditEvent（可选 audit_sink）
```

模型：

```python
PluginInvocation(
    invocation_id="step1",
    capability="echo",
    payload={"text": "hello"},
    depends_on=(),
    timeout_seconds=30,
)
```

语义：

```text
capability 匹配 plugin.id / plugin.port / plugin.kind
同 capability 多个插件时按 plugin_id 排序选第一个
依赖失败 -> 该节点 skipped，不执行
独立节点继续执行（失败隔离）
超时 -> status=timeout
图必须有向无环；重复 id / 未知依赖 / cycle 直接拒绝
```

DSH 关闭时仍可运行：只使用本地 PluginRegistry / PluginRunner，不读取 DSH session。

## 跨插件 Evidence / Audit（P0.10）

`run_dag(..., task_id=..., correlation_id=...)` 会为未显式指定的 invocation 注入
共享 task/correlation。每次成功后产生 AuditEvent，包含：

```text
plugin_id / run_id / correlation_id / task_id
evidence_refs（invocation + output）
model.provider / model.model
human_gate 引用
```

结果中的 `audit_event_id` 可回查 AuditEvent。`human_gate` 只是引用，不替代
human decision 表。
