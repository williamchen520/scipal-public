# Multi-Model Plugin Smoke（P0.11）

```bash
python scripts/multi_model_plugin_smoke.py
```

验证三个插件各自独立绑定：

```text
literature / claim-verifier-nli
  provider=ollama
  model=qwen2.5:3b
  api_key_ref=SCIPAL_LLM_API_KEY

bio / bayes_lab
  provider=openai
  model=deepseek-chat
  api_key_ref=SCIPAL_BIO_MODEL_API_KEY

test / echo
  provider=openai
  model=echo-test-model
  api_key_ref=SCIPAL_ECHO_MODEL_API_KEY
```

检查：

```text
provider/model 三维组合不同
api_key_ref 不同
解析后的 key 不同（只做内存比较，不输出 key）
每个插件使用独立 LLMClient / ModelGateway 实例
```

离线 smoke 不调用真实模型 API；只验证配置隔离和 gateway 构造。
