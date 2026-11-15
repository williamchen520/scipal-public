# CodeRAG Repo-map Rerank（W3）

> 日期：2026-11-16  
> 结论：query-aware repo map 重排有正贡献；已设为默认 `bm25_map`  
> 但只验证 10 库/200+188 条，不是普遍质量保证

---

## 1. 方法

```text
BM25 top100
+ build_repomap(query) 文件先验
-> score * (1 + alpha * prior/max_prior)
-> top-k
```

α：

```text
dev 网格 0 / 0.1 / 0.25 / 0.5 / 1.0
选 1.0
held-out 只测 0 / 0.5 / 1.0
```

## 2. Dev 200

| α | file@1 | file@3 |
|---|---|---|
| 0.0 | 0.670 | 0.780 |
| 0.1 | 0.705 | 0.800 |
| 0.25 | 0.745 | 0.825 |
| 0.5 | 0.790 | 0.860 |
| 1.0 | **0.855** | **0.895** |

## 3. Offset held-out 188

| α | file@1 | file@3 |
|---|---|---|
| 0.0 | 0.654 | 0.750 |
| 0.5 | 0.761 | 0.846 |
| 1.0 | **0.819** | **0.883** |

## 4. 延迟

```text
200 条 dev，P95 385.9 ms
```

## 5. 决策

```text
生产默认 bm25_map
bm25 保留回退
```

仍是 BM25 派生，不是 codeRAG 模型。

## 6. 边界

```text
repo map 用 query 的 symbol/path 种子
不是标签泄漏，但会受 query 形式影响
只验证 10 库
真实 1M 代码库未验证
```

不能宣称“所有 query 都提升”。

## 7. 文件

```text
code_rag/rerank.py
eval/code_rag_stack/context_rerank.py
eval/code_rag_stack/context_rerank_dev.json
eval/code_rag_stack/context_rerank_holdout.json
eval/code_rag_stack/per_library_20_bm25_map.json
```
