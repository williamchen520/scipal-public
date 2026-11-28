# CodeRAG C3：检索质量冲刺

> 日期：2026-11-15  
> 状态：已合并（人类批准）；质量门未过  
> 结论：exact symbol / alias / path 重排改善开发集，但跨库 held-out file@1 0.75，不达 0.85

---

## 1. 改动

```text
单 token 精确符号强加权
多 token 按符号覆盖率加权
read/load/write 动词前缀加权
查询缩写扩展：
  pca / umap / log1p / dotplot / dpt / diffmap / read_10x_mtx
plotting 路径在非绘图查询下降权
```

## 2. 评估（必须区分用途）

### 开发集 e3_20

```text
file_hit@1    0.90
file_hit@3    0.95
symbol_hit@1  0.80
```

已用于调参。

### 第二组 e3_holdout_20

```text
file_hit@1    0.80
file_hit@3    0.85
symbol_hit@1  0.80
```

已用于错误分析，不再是 held-out。

### 第三组 e3_final_20

调参后：

```text
file_hit@1    0.85
file_hit@3    0.95
file_hit@5    1.00
symbol_hit@1  0.60
```

这组也被用于调参，只能算开发集。

### 独立跨库 e3_crosslib_20（nf-core/rnaseq）

只跑一次：

```text
cases         20
file_hit@1    0.75   < 0.85 FAIL
file_hit@3    0.80   < 0.95 FAIL
file_hit@5    0.85
symbol_hit@1  0.75
symbol_hit@5  0.85
MRR           0.7996
nDCG@10       0.8342
P50           348ms
```

## 3. 结论

```text
C3 未通过
不能把 0.85/0.95 当泛化结果
跨库泛化仍是主要问题
不合并 C3
```

## 4. 模型/reranker 负结果

```text
bge-reranker-base 重排 top30
  file@1 0.35，P50 7.6s -> 否决

bge-small-en-v1.5 直接 embedding
  file@1 0.60 -> 否决

bge-base-en-v1.5 直接 embedding
  file@1 0.35 -> 否决
```

结论：

```text
换通用模型/reranker 没有解决跨库泛化
下一步需要代码领域训练/微调，或更强的符号/调用图统计特征
不能靠继续手写权重
```

## 5. 下一步

```text
换代码检索模型/reranker，而不是继续手写权重
补 nf-core/Scanpy 两个库的分层评估
把 query alias 从手写表改成可审计词典
```

## 6. 结果文件

```text
eval/code_rag_stack/e3_20_result.json
eval/code_rag_stack/e3_holdout_20_result.json
eval/code_rag_stack/e3_final_20_result.json
eval/code_rag_stack/e3_crosslib_20_result.json
```
