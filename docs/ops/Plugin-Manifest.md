# Plugin Manifest / Registry（P0.8）

插件 manifest 声明统一字段：

```text
plugin_id / id
version
kind: rag | agent | tool | service
capabilities
model_binding (provider / model / api_key_ref)
data_scopes
health
audit
effect_class / idempotency / receipt / cancel / compensation
```

发现方式：

```text
plugins/manifests/*.yaml  -> services.plugins.PluginRegistry
plugins/*/plugin.toml      -> plugins.sdk.load_manifest
```

Registry 扫描目录而不是写死插件清单。当前注册：

```text
echo (最小测试插件, tool)
claim-verifier-rule / claim-verifier-underdetermines / claim-verifier-nli
retriever-bm25 / retriever-dense / retriever-hybrid / retriever-hybrid-rerank
bayes_lab / citation_integrity / data_sandbox (TOML)
```

示例：

```yaml
kind: rag
data_scopes: [public, workspace]
health:
  mode: local
audit:
  required: true
  evidence_required: true
```
