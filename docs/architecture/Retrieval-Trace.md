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

## 4. P2a 已完成

现在 trace 的 pool 包含：

```text
rerank_score for every pooled candidate
```

实现方式：

```text
reranker.rerank(... top_k=len(pool))
```

只多记录分数，不改变 top-k 输出。

## 5. P2b parity

```text
scripts/retrieval_lab.py
  replay: pool + rerank_score -> final order
  parity: replay == trace.final
```

边界：

```text
不调用 DB / embedding / reranker
只读 trace
```

命令：

```bash
python scripts/retrieval_lab.py --trace logs/retrieval-traces.jsonl
```

当前测试是 synthetic trace；还没有真实 trace parity。

---

## 6. 下一步

```text
1. 用真实检索跑一批 trace
2. 跑 parity，必须 100% 通过
3. 再做参数消融
```

在真实 parity 通过前，不调参、不接基座。

## 7. 真实 parity（2026-11-17）

```text
app rebuilt with SCIPAL_RETRIEVAL_TRACE=1
5 evidence queries
5 traces
```

结果：

```text
traces=5
parity_ok=5
parity_rate=1.0
```

结论：

```text
Lab replay 能复现基座 final order
可以进入参数消融
```

仍未做：

```text
评测集指标
参数搜索
候选上线
```

```text
trace 目前是采样/实验状态，不保证长期开启
生产开启前要加轮转和保留策略
```
