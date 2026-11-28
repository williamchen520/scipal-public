# S1 方案表：召回基线评测

> 阶段：S1  
> 状态：已完成  
> 目标：在改任何召回算法前，先确认生产路径、建立可复现基线、定位失败类型。  
> 原则：没有基线的调参不算优化。

---

## 1. 要回答的问题

```text
1. /api/search、/api/evidence、/api/qa/ask 实际走哪条召回？
2. sentence-window 是否在主路径上？
3. 当前瓶颈是召回、排序、上下文，还是答案生成？
4. sentence-window 参数是否值得改？
```

---

## 2. 路径盘点

| 入口 | 当前实现 | 要确认 |
|---|---|---|
| `/api/search` | UnifiedRetriever / hybrid | paragraph / sentence / chunk |
| `/api/evidence` | evidence bundle + FTS fallback | 是否 sentence-first |
| `/api/qa/ask` | search + answer | 引用覆盖 |
| `SentenceHybridRetriever` | 实验实现 | 是否被生产引用 |
| `UnifiedRetriever` | paragraph hybrid + seeds | sentence window 是否接入 |

产出：

```text
docs/experiments/S1-path-map.md
```

---

## 3. 数据集

### 公共集

```text
SciFact
LitQA2
```

使用现有：

```text
eval/scifact_*.py
eval/litqa2_benchmark.py
```

### 内部集

```text
50 个问题
  20 factoid
  10 method
  10 dataset
  5 comparison
  5 contradiction / limitation
```

每个问题必须有：

```text
gold paper
gold sentence_id（可多选）
```

---

## 4. 指标

```text
Evidence Recall@10 / @20
nDCG@10
MRR
citation coverage
answer support rate
P50 / P95 latency
```

分路径：

```text
paragraph
sentence
sentence-window
FTS fallback
```

---

## 5. 实验矩阵

| 编号 | 实验 | 变量 | 目的 |
|---|---|---|---|
| S1-A | 路径基线 | 4 条路径 | 找出实际最优 |
| S1-B | window 消融 | 0/1/2/3 句 | window 是否有效 |
| S1-C | 词法 | OR vs AND/短语 | 降噪 |
| S1-D | rerank pool | 30/50/80 | 召回-精排平衡 |
| S1-E | section routing | on/off | 方法/结果分流 |
| S1-F | 去重 | on/off | 近义句冗余 |
| S1-G | query expansion | on/off | 缩写/同义词 |

S1-B 只在 S1-A 证明 sentence-window 在线时执行。

---

## 6. 产物

```text
eval/results/s1_baseline.json
eval/results/s1_window_ablation.json
docs/experiments/S1-report.md
docs/experiments/S1-failure-taxonomy.md
```

失败分类：

```text
not_indexed
retrieval_miss
ranking_miss
window_dilution
citation_miss
answer_hallucination
```

---

## 7. 验收

```text
1. 四条路径都有 baseline
2. 每个指标可复现
3. 至少 50 个内部问题
4. failure taxonomy 有计数
5. 给出“是否改 sentence-window”的结论
6. 不先改生产默认参数
```

---

## 8. 不在 S1

```text
改 embedding 模型
重写 reranker
接新向量库
调生产默认
用单篇论文调参
```

---

## 9. S1.0 结果

```text
/api/evidence/search -> SentenceHybridRetriever
/api/qa/ask -> UnifiedRetriever
/api/search/hybrid -> HybridRetriever
sentence-window only in evidence
```

## 10. S1.1 结果

```text
50 questions
10 papers
20 factoid / 10 method / 10 dataset / 5 comparison / 5 contradiction
gold sentence validation: 0 bad
```

## 11. S1.2 结果

```text
SciFact 693
  doc_recall@10 0.8283
  sentence_recall@10 0.7951
  mrr 0.6334

LitQA2
  blocked: Europe PMC timeout
```

## 12. S1.3 结果

```text
sentence backend
R@10 0.6000
R@20 0.6200
MRR 0.4329
nDCG@10 0.6021

unified blocked: Chroma paragraphs missing
S1.4 skipped: window cannot affect recall
```

## 13. S1.5 结果

```text
20 misses
retrieval_miss 16
paper_sentence_miss 2
ranking_miss 1
context_miss 1
window not implicated
```

## 14. S1.6 决策

```text
不调 sentence-window
先修 unified / QA
优先 paper 级召回
保留 held-out
验收门槛：dev +5pt / SciFact 不降 / P95 <2x / held-out 确认
```

## 15. 执行顺序

```text
S1.0 路径盘点
S1.1 内部问题集
S1.2 跑公共集
S1.3 跑内部集
S1.4 window 消融（条件）
S1.5 failure taxonomy
S1.6 决策报告
```

## 15. S1.7 标签审计

```text
gold 结构 50/50
20 misses: 16 true / 1 false negative / 3 ambiguous
strict 0.60
adjudicated max 0.6667 dev
```

## 16. S1.8 v1.1 标签修正

```text
v1 strict 0.6000
v1.1 corrected 0.6800
+8pt 来自 4 个标签修正，不是模型提升
```
