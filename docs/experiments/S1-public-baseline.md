# S1.2 公共集基线

> 日期：2026-11-15  
> 状态：SciFact 完成；LitQA2 外部阻塞  
> 结论：SciFact sentence Recall@10 0.795；该 smoke harness 不是生产 PG 检索

---

## 1. SciFact

数据：

```text
eval/data/scifact/scifact/corpus.jsonl
eval/data/scifact/scifact/queries.jsonl
eval/data/scifact/scifact/qrels/
```

兼容数据：

```text
eval/data/scifact/s1/corpus.jsonl
eval/data/scifact/s1/claims_train.jsonl
```

claims 由 queries metadata 生成：

```text
693 claims
```

运行：

```powershell
python -m eval.scifact_benchmark `
  --build `
  --data-dir eval/data/scifact/s1 `
  --db data/benchmark_scifact_s1.db `
  --limit 693 `
  --output eval/results/s1_scifact.json
```

结果：

```text
claims              693
doc_recall@10       0.8283
sentence_recall@10  0.7951
mrr                 0.6334
```

结果文件：

```text
eval/results/s1_scifact.json
eval/results/s1_public_baseline.json
```

## 2. 重要限制

`eval/scifact_benchmark.py` 是 **SQLite FTS smoke harness**：

```text
不是生产 PostgreSQL hybrid retrieval
不是 sentence-window
不是 reranker
```

所以：

```text
0.795 是 bench-local baseline
不能当作生产召回指标
```

S1.3 必须跑生产 `/api/evidence/search`。

## 3. LitQA2

数据已下载：

```text
data/lab-bench/LitQA2/litqa-v2-public.jsonl
```

构建尝试：

```powershell
python -m eval.litqa2_benchmark --build --limit 20
```

阻塞：

```text
Europe PMC search timeout
```

单 DOI 探测：

```text
10.1128/msphere.00109-24
search timeout ~21s
```

因此：

```text
LitQA2 baseline = blocked by external network
不伪造 0 分
```

## 4. 结论

```text
SciFact: 可复现，已记录
LitQA2: 外部网络阻塞，未完成
生产召回基线: S1.3 继续
```

## 5. 文件

```text
eval/results/s1_scifact.json
eval/results/s1_public_baseline.json
docs/experiments/S1-public-baseline.md
```
