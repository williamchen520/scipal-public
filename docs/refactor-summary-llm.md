# Refactor: summary_llm 通过 ModelGateway

[OVERWRITE_ALLOW]

## 范围

`services/search/summary_llm.py` 的默认 Ollama 调用此前直接拼接 HTTP payload
并用 `urllib` POST `/api/chat`，绕过了 ModelGateway。

## 变更

```text
保留 summarize(title, text, model, llm) 接口不变；
默认路径改为 ModelGateway(LLMClient(...), data_class="internal", local_only=True)；
调用 gateway.chat(...)，不再直接发 HTTP；
llm 注入接口保持可用，用于测试/自定义实现。
```

## 行为

```text
ModelGateway 校验 local-only 与 data_class；
本地 Ollama 可用时正常摘要；
调用异常仍按原行为返回空字符串。
```

## 验证

```text
python -m unittest tests.test_summary_llm tests.test_model_gateway
python scripts/check_plugins.py
```
