# Plugin Audit（P0.6）

`PluginRunner` 支持可选 `audit_sink`。每次运行（成功或失败）都会产生
`AuditEvent`，包含：

```text
plugin_id
run_id
task_id / correlation_id
plugin_version
port
latency_ms
model.provider / model.model
evidence_refs
status
```

不包含：

```text
原始 input / output 中可能存在的敏感内容
API key
真实 API key 值
```

`model_binding.api_key_ref` 只用于解析本地 env，不写入审计。

示例：

```python
runner = PluginRunner(registry, audit_sink=events.append)
runner.run("echo", {"text": "hello"})
```

审计链的持久化仍由调用方通过 `append_audit(conn, event)` 写入
`public.audit_events`，与现有 audit chain / HMAC 保持一致。
