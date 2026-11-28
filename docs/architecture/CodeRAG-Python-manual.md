# CodeRAG Python 手工 held-out

> 日期：2026-11-15  
> 状态：0.35 → 0.50；未过门  
> 结论：可审计动词/术语扩展有效，但仍不足以解决 Python 自然语言

---

## 1. 数据集

20 条，5 个 Python 库 × 4：

```text
scanpy
anndata
squidpy
scvi-tools
snakemake
```

文件：

```text
eval/code_rag_stack/python_manual_20.json
```

## 2. 结果

### 基线

```text
file@1 0.35
file@3 0.65
```

### alias 扩展后

```text
file@1 0.50
symbol@1 0.40
```

按库：

| 库 | file@1 |
|---|---|
| scanpy | 0.50 |
| anndata | 0.50 |
| squidpy | 0.25 |
| scvi-tools | 0.25 |
| snakemake | 1.00 |

## 3. 有效改动

```text
load/open -> read
persist/save -> write
combine -> concat
annotated data matrix -> anndata
variational inference -> scvi
neighborhood enrichment -> nhood
spatial autocorrelation -> autocorr
```

全部在 `code_rag/aliases.json`，带 reason/source。

## 4. 无效改动

```text
文件级分数聚合
整体仍 0.50
已回退
```

## 5. 失败类型

```text
“annotated data matrix container” -> AnnData
  需要类名/概念映射

“combine multiple anndata objects” -> concat
  需要 API 语义

“variational inference for single cell” -> SCVI
  需要领域模型名
```

这些不是再加一个路径权重能稳定解决的。

## 6. S1 判断

```text
10 库 / 17.5k units / coverage 100%  PASS
Python 手工 held-out file@1 0.50       FAIL
```

所以：

```text
S1 基础设施完成
S1 Python 质量未完成
不扩 100 库
```

## 7. 下一步

```text
1. 真实 issue/commit query 替代人工猜题
2. 多解 query 允许 alternative paths
3. 固定新 held-out 后再调
4. 不再对 20 条手工集调权重
```
