# S1.6 召回决策报告

> 日期：2026-11-15  
> 状态：完成  
> 结论：不调 sentence-window；先修 QA/unified 依赖，再做 paper 级召回

---

## 1. 基线汇总

### SciFact

```text
claims              693
doc_recall@10       0.8283
sentence_recall@10  0.7951
mrr                 0.6334
```

限制：

```text
SQLite FTS smoke harness
不是生产 PG hybrid
不是 sentence-window
```

### 生产 evidence（sentence）

```text
questions               50
evidence_recall@10      0.6000
evidence_recall@20      0.6200
mrr                     0.4329
ndcg@10                 0.6021
```

分类：

```text
comparison    0.80
method        0.70
factoid       0.65
dataset       0.40
contradiction 0.40
```

### 失败分类

```text
20 misses

retrieval_miss       16
paper_sentence_miss   2
ranking_miss          1
context_miss          1
```

---

## 2. 阻塞

### LitQA2

```text
status blocked
reason Europe PMC search timeout
```

### unified / QA

```text
SCIPAL_EVIDENCE_BACKEND=unified
chromadb.errors.NotFoundError: Collection [paragraphs] does not exist
```

`/api/qa/ask` 使用同一个 `UnifiedRetriever`，因此 QA 基线也被阻塞。

---

## 3. 决策

### D1：不调 sentence-window

```text
window 只提供上下文
context_scored=False
不参与排序
```

证据：

```text
sentence-window 不影响 Evidence Recall@k
80% miss 是 gold paper 没进 top20
```

因此：

```text
不调 max_chars / max_scan / relevance_threshold 来提 recall
```

### D2：先修 unified / QA

```text
UnifiedRetriever 依赖 Chroma paragraphs collection
当前 PG-only 环境没有该 collection
```

必须先决定：

```text
A. 恢复 Chroma
B. 改 UnifiedRetriever 走 PG
C. 只在有 Chroma 的环境启用 unified
```

否则无法评 QA。

### D3：下一轮优先 paper 级召回

```text
不是先做 sentence rerank
不是先做 window
```

候选方向：

```text
query expansion / abbreviation
section-aware routing
entity boost
paper-level candidate generation
metadata filters
```

### D4：保留 held-out

```text
50 题不能既调参又当最终测试
```

后续：

```text
30 dev / 20 held-out
或另建 20 题 held-out
```

### D5：改动验收门槛

```text
Dev R@10 提升 >= 5 points
SciFact 不下降
P95 latency < 2x
held-out 确认
```

---

## 4. 下一轮实验顺序

```text
S2.0 修 UnifiedRetriever 的 Chroma/PG 依赖
S2.1 query expansion / abbreviation
S2.2 section-aware routing
S2.3 paper-level candidate generation
S2.4 50 题复测 + held-out
S2.5 window context utility（只在 QA 通路恢复后）
```

---

## 5. 不做

```text
不调 window 参数提 recall
不用 50 题反复调参后当最终结果
不把 SciFact SQLite smoke 当生产指标
不伪造 LitQA2 / QA 分数
```

---

## 6. 结论

```text
S1 完成

真正的瓶颈：
  paper 级召回缺失
  unified/QA 依赖阻塞
  dataset/contradiction 查询覆盖不足

不是：
  sentence-window 参数
```
