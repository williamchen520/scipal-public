# 检索 Trace（P1）

> 日期：2026-11-17  
> 状态：旁路记录，默认关闭  
> 原则：不改排序，只记录可复现输入

---

## 1. 启用

```text
SCIPAL_RETRIEVAL_TRACE=1
SCIPAL_RETRIEVAL_TRACE_PATH=logs/retrieval-traces.jsonl
```

默认关闭。

---

## 2. 记录字段

```text
trace_id
timestamp_unix
query
config_id
config
  backend / lexical_weight / paragraph_weight / section_boost
  top_k / paragraph_top_k / sentence_top_k / rerank_pool
pool
  sentence_id / para_id / paper_id
  lexical_score / paragraph_prior
  lexical_rank / paragraph_rank
final
  rerank score + anchor metadata
latency_ms
```

`config_id` 是配置的 sha256 前缀，用于版本对齐。

---

## 3. 边界

```text
不改排序
不写数据库
不参与在线决策
只追加 JSONL
```

---

## 4. 为什么 P2 还不能直接跑

当前 trace 只有：

```text
rerank 后的 top-k 分数
```

没有：

```text
候选池全量 rerank 分数
```

所以 Lab 目前只能：

```text
对 top-k 做后置重排
```

不能真正重算：

```text
pre-rerank fusion weights
```

要做完整 parity，下一步必须补：

```text
pool -> reranker scores for all candidates
```

或者复制“决策层”而不是整个引擎。

---

## 5. 下一步

```text
P1  完成 trace + config hash
P2a 补 pool 全量 rerank 分数
P2b baseline parity
P3  参数消融
```

在 P2b 通过前，不调参、不接基座。
