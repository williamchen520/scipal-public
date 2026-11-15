# CodeRAG BM25 vs codeRAG（200 条 per-library）

> 日期：2026-11-15  
> 结论：总体接近；分库互补；BM25 保留为默认，hybrid 待验证

---

## 1. 同一数据集

```text
10 库 × 20 条 = 200
```

## 2. 总体

| 方法 | file@1 | file@3 | P95 |
|---|---|---|---|
| codeRAG | 0.675 | 0.755 | 1,886 ms |
| BM25 | 0.670 | 0.790 | ~110 ms |

结论：

```text
总体几乎持平
BM25 延迟低一个数量级
```

## 3. 分库

| 库 | BM25 file@1 | codeRAG file@1 |
|---|---|---|
| scanpy | 0.95 | 0.45 |
| anndata | 0.85 | 0.35 |
| squidpy | 1.00 | 0.20 |
| scvi-tools | 0.80 | 0.50 |
| snakemake | 0.90 | 0.30 |
| ggplot2 | 0.25 | 1.00 |
| dplyr | 0.40 | 1.00 |
| nf-core/rnaseq | 0.40 | 1.00 |
| scrnaseq | 0.55 | 0.95 |
| atacseq | 0.60 | 1.00 |

注意：

```text
R/NF 的 query 是 symbol-smoke
不是自然语言
所以 codeRAG 1.00 不能代表语义能力
```

## 4. 解释

```text
Python: 自然语言/docstring -> BM25 强
R/NF: 符号拆词 -> codeRAG 的 symbol/alias 强
```

这不是“谁更好”，是：

```text
不同 query 类型需要不同召回
```

## 5. 决策

```text
BM25 默认（延迟/稳定）
codeRAG 保留实验/图导航
hybrid 需要单独验证
```

不直接上 hybrid 的原因：

```text
RRF 权重/候选集未验证
可能过拟合 200 条
需要固定 held-out
```

## 6. 文件

```text
eval/code_rag_stack/per_library_20_bm25.json
eval/code_rag_stack/per_library_20_result.json
eval/code_rag_stack/per_library_eval.py
```
