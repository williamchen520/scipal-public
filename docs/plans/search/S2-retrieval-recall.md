# S2 召回改进方案

> 日期：2026-11-15  
> 状态：S2.3d rejected；S2 关闭，无 accepted 召回改动  
> 目标：先修依赖，再做 paper 级召回，不调 sentence-window

---

## 0. 前置结论

来自 S1.6：

```text
80% miss = gold paper 未进 top20
sentence-window 不影响 recall
unified/QA 依赖未修
```

---

## 1. 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| S2.0 | UnifiedRetriever 的 Chroma/PG fallback | done |
| S2.1 | query expansion / abbreviation | rejected |
| S2.2 | section-aware routing | below threshold |
| S2.3 | paper-level candidate generation (FTS) | rejected |
| S2.3b | paper title/abstract embeddings | rejected |
| S2.3c | paper candidate fusion + quota | failed |
| S2.3d | separate base/paper rerank | rejected |
| S2.4 | 50 题复测 + held-out | planned |
| S2.5 | window context utility | blocked |

---

## 2. S2.1 query expansion（rejected）

结果：

```text
dev R@10 0.60 -> 0.60
0 hit changes
latency 1.94x
```

不启用默认。

## 3. S2.1 query expansion 原计划

目标：

```text
把 dataset / contradiction 问题的泛化查询，扩展成能命中论文表达的查询
```

候选：

```text
acronym expansion
entity normalization
paper-title-aware expansion
section-biased expansion
```

验收：

```text
dev R@10 +5 points
SciFact not lower
P95 < 2x
held-out confirm
```

---

## 3. S2.2 section-aware routing

结果：

```text
dev R@10 0.6000 -> 0.6333 (+3.33pt)
latency 1.56x
below +5pt
```

默认关闭。

## 4. S2.2 section-aware routing 原计划

目标：

```text
dataset 问题 -> Methods / Data
contradiction 问题 -> Discussion / Limitations
```

不做：

```text
全局 window 调参
```

---

## 4. S2.3 paper-level candidates

结果：

```text
paper FTS OR 10/30
plainto 0/30
sentence R@10 no gain
rejected
```

## 5. S2.3b paper embeddings

结果：

```text
paper Recall@8 14/30
paper Recall@50 20/30
FTS+vector union 21/30
top8 加入 sentence -> 挤掉 base
rejected
```

## 6. S2.3c fusion + quota

结果：

```text
union paper recall 21/30
quota 3-query smoke 0/3
shared rerank pool 仍丢 base
code reverted
```

## 7. S2.3d separate rerank

结果：

```text
R@10 0.6000 unchanged
nDCG 0.6468 -> 0.6268
latency 3.56x
rejected
```

S2 关闭：没有 accepted 召回改动。

## 8. S2.3 paper-level candidates 原计划

目标：

```text
先保证 gold paper 进候选
再谈 sentence rank
```

候选：

```text
paper title/abstract vector
paper-level FTS
entity/section metadata
```

---

## 5. S2.4 复测

```text
30 dev / 20 held-out
```

指标：

```text
Evidence Recall@10 / @20
MRR
nDCG@10
P50/P95
```

---

## 6. S2.5 window

只在 QA 通路恢复后：

```text
测 context utility
不测 recall
```

---

## 7. 不做

```text
不用 window 参数提 recall
不重复用 50 题调参
不把单条 unified 当 50 题结果
```
