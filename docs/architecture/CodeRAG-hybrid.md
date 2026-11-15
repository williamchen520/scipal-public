# CodeRAG Hybrid：BM25 + codeRAG

> 日期：2026-11-16  
> 结论：hybrid 有小幅提升，但冷启动 22s；生产默认仍 BM25

---

## 1. 实现

```text
BM25 top50
+ codeRAG top50
-> RRF (1/(60+rank))
```

## 2. 200 条 dev

| 方法 | file@1 | file@3 | P95 |
|---|---|---|---|
| BM25 | 0.670 | 0.790 | ~110ms |
| codeRAG | 0.675 | 0.755 | 1,886ms |
| hybrid | 0.690 | 0.845 | 388ms |

## 3. Offset held-out（188 条，只测一次）

| 方法 | file@1 | file@3 |
|---|---|---|
| BM25 | 0.670 | 0.755 |
| codeRAG | **0.617** | 0.723 |
| hybrid | **0.686** | **0.824** |

hybrid 相对 BM25：

```text
file@1 +1.6 点
file@3 +6.9 点
```

## 4. 但不能做默认

生产首次 hybrid 查询：

```text
22.4 秒
```

原因：

```text
SentenceTransformer 冷加载
```

虽然热态 P95 388ms，但首查不可接受。

## 5. 决策

```text
生产默认：BM25
hybrid：可选实验
codeRAG：实验
```

如果以后要上 hybrid：

```text
启动预热模型
或独立 embedding 服务
或缓存 query embedding
```

## 6. 文件

```text
code_rag/hybrid.py
eval/code_rag_stack/per_library_20_hybrid.json
eval/code_rag_stack/per_library_holdout_20_hybrid.json
```
