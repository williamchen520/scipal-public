# Plugin Model Bindings（P0.5）

插件manifest通过 `model_binding` 独立声明模型 API，不共享隐式全局配置：

```yaml
model_binding:
  provider: ollama
  model: qwen2.5:3b
  api_key_ref: SCIPAL_LLM_API_KEY
```

```toml
[model_binding]
provider = "openai"
model = "deepseek-chat"
api_key_ref = "SCIPAL_BIO_MODEL_API_KEY"
```

规则：

```text
provider / model / api_key_ref 由每个插件独立声明；
api_key_ref 只能写 env 变量名，不能写真实 key；
实际模型调用仍必须经 ModelGateway；
Literature RAG 与 Bio Agent 可使用不同 provider/model/key ref。
```

当前示例：

```text
claim-verifier-nli  provider=ollama, model=qwen2.5:3b, key_ref=SCIPAL_LLM_API_KEY
bayes_lab           provider=openai, model=deepseek-chat, key_ref=SCIPAL_BIO_MODEL_API_KEY
```

`bayes_lab` 目前是离线 GP-UCB 插件，binding 是 manifest 级配置声明；实际模型调用路径
在后续插件接入时仍由 ModelGateway enforce。
