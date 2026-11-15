# S1.3 生产内部集基线

> 日期：2026-11-15  
> 状态：sentence 路径完成；unified / QA 阻塞  
> 结论：Evidence Recall@10 0.60；sentence-window 参数不会改变该指标

---

## 1. 设置

```text
50 questions
10 papers
/api/evidence/search
SCIPAL_EVIDENCE_BACKEND=sentence
top_k=20
```

结果：

```text
eval/results/s1_internal_evidence.json
```

## 2. 总体指标

```text
questions               50
evidence_recall@10      0.6000
evidence_recall@20      0.6200
anchor_recall@10        0.6000
mrr                     0.4329
ndcg@10                 0.6021
elapsed                 217.2s
```

## 3. 分类

| 类别 | n | Recall@10 | Recall@20 | MRR |
|---|---:|---:|---:|---:|
| comparison | 5 | 0.80 | 0.80 | 0.550 |
| factoid | 20 | 0.65 | 0.65 | 0.500 |
| method | 10 | 0.70 | 0.70 | 0.496 |
| dataset | 10 | 0.40 | 0.50 | 0.260 |
| contradiction | 5 | 0.40 | 0.40 | 0.267 |

弱项：

```text
dataset
contradiction
```

## 4. unified 路径阻塞

尝试：

```text
SCIPAL_EVIDENCE_BACKEND=unified
```

失败：

```text
chromadb.errors.NotFoundError: Collection [paragraphs] does not exist
```

`/api/qa/ask` 同样使用 `UnifiedRetriever`，因此 QA 生产基线也被同一问题阻塞。

文件：

```text
eval/results/s1_internal_evidence_unified.json
```

## 5. 关键结论

```text
sentence-window 只影响 anchor 之后的上下文
不参与排序
context_scored=False
```

因此：

```text
window 0/1/2/3 不会改变 Evidence Recall@k
```

S1.4 不应再做“window 提高 recall”的消融；  
应改为“window 对答案上下文/引用质量”的评估。

## 6. 下一步

```text
1. 修 UnifiedRetriever 的 Chroma 依赖（PG-only）
2. 再跑 QA 基线
3. 针对 dataset/contradiction 做 failure taxonomy
4. window 只测 context utility
```

## 7. 文件

```text
eval/results/s1_internal_evidence.json
eval/results/s1_internal_evidence_unified.json
docs/experiments/S1-internal-baseline.md
```
