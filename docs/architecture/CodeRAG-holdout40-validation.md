# 正式 Held-out 复验：bm25_map / offset 40

> 日期：2026-11-16  
> 规格 hash：`facf02b0f314cfadf1eb2e6252c0a68b707f0173fd153b549e595d5204244caa`  
> 结论：PASS；但无独立 reviewer

---

## 1. 预注册

```text
spec: eval/specs/coderag-bm25-map-holdout40.json
hash: facf02b0f314cfadf1eb2e6252c0a68b707f0173fd153b549e595d5204244caa
```

在任何 eval 之前写入。

## 2. 数据

```text
10 库
offset 40
179 条
从未参与调参
```

## 3. 结果

| 方法 | file@1 | file@3 |
|---|---|---|
| BM25 | 0.6872 | 0.7709 |
| bm25_map | **0.8212** | **0.8939** |

配对 bootstrap：

```text
delta file@1 +0.1341
95% CI [0.0726, 0.2011]
```

CI 不含 0。

## 4. 外部锚点

```text
CoIR / CodeSearchNet-python
ES BM25 全量 14,918
nDCG@10 0.7757
```

不能和 file@1 直接比较；只作为外部基准存在。

## 5. 决策

```text
PASS
bm25_map 保持生产默认
```

没有绝对阈值；只看相对 baseline + CI。

## 6. 诚实边界

```text
reviewer 仍是 pending independent review
不是双人复核完成
不是外部数据集
只是新 held-out
```

所以结论仅适用于：

```text
10 库 / 179 条 / file@1
```

## 7. 文件

```text
eval/specs/coderag-bm25-map-holdout40.json
eval/specs/coderag-bm25-map-holdout40.sha256
eval/code_rag_stack/per_library_holdout_40.json
eval/code_rag_stack/per_library_holdout_40_bm25.json
eval/code_rag_stack/per_library_holdout_40_bm25_map.json
eval/code_rag_stack/eval_holdout40_result.json
```
