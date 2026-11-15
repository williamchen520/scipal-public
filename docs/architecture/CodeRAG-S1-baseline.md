# CodeRAG S1 基线：10 库 / 100 条 per-library

> 日期：2026-11-15  
> 结论：10 库已入库；coverage 100%；Python 自然语言仍是瓶颈  
> 不宣称 S1 整体通过

---

## 1. 规模

```text
主库          10
code_units    17,537
indexable     15,509
missing embed 0
coverage      100%
源码          135.9 MB
```

## 2. 评测构造

```text
100 条 = 10 库 × 10 条
Python：docstring 首句
R/Nextflow：符号词组 smoke（明确标注）
```

文件：

```text
eval/code_rag_stack/per_library_10.json
eval/code_rag_stack/per_library_10_result.json
```

## 3. Per-library 结果

| 库 | 语言 | file@1 | file@3 | symbol@1 |
|---|---|---|---|---|
| scanpy | Python | 0.40 | 0.60 | 0.00 |
| anndata | Python | 0.50 | 0.50 | 0.00 |
| squidpy | Python | 0.40 | 0.50 | 0.20 |
| scvi-tools | Python | 0.40 | 0.60 | 0.20 |
| snakemake | Python | 0.30 | 0.60 | 0.10 |
| ggplot2 | R | 1.00 | 1.00 | 1.00 |
| dplyr | R | 1.00 | 1.00 | 1.00 |
| nf-core/rnaseq | Nextflow | 1.00 | 1.00 | 1.00 |
| nf-core/scrnaseq | Nextflow | 1.00 | 1.00 | 1.00 |
| nf-core/atacseq | Nextflow | 1.00 | 1.00 | 1.00 |

## 4. 解释

R/Nextflow 的 1.0 **不是自然语言能力**：

```text
query 基本是符号拆词
例如 “BBMAP BBSPLIT” -> BBMAP_BBSPLIT
```

Python 的 docstring 查询更接近自然语言：

```text
file@1 0.30–0.50
symbol@1 0.00–0.20
```

结论：

```text
代码 RAG 的准确率高度依赖 query 类型
不能用 symbol-smoke 的 1.0 代表整体
```

## 5. S1 判断

```text
10 库 / 17.5k units / coverage 100%  PASS
Python 自然语言 file@1                    FAIL
symbol-smoke                             PASS（但不算质量）
```

所以：

```text
S1 基础设施完成
S1 质量未完成
不进入 100 库
```

## 6. 下一步

```text
1. 把 Python docstring query 做成真正 held-out（人工抽检）
2. 针对 Python 自然语言做候选/查询扩展
3. units <30k，补第二批前先看 Python 是否提升
4. 不调参数直到新 held-out 固定
```

## 7. 文件

```text
eval/code_rag_stack/build_per_library_cases.py
eval/code_rag_stack/per_library_eval.py
eval/code_rag_stack/per_library_10.json
eval/code_rag_stack/per_library_10_result.json
```

## 8. 后续尝试（否决）

```text
FTS AND/OR 均未提升 Python file@1
仍为 0.30–0.50
见 CodeRAG-Python-NL.md
```

## 9. 手工 Python 后续

```text
20 条手工集：file@1 0.35 -> 0.50
见 CodeRAG-Python-manual.md
```
