# CodeRAG W0–W5 收口状态

> 日期：2026-11-15  
> 结论：W0/W1/W5 收口；W2/W3 部分；W4 adapter 未完成  
> Pass@K / AST / CodeBLEU 延后

---

## 1. 指标补充

已写入计划 v2：

```text
Pass@K    代码生成，需要测试，当前不用
AST 匹配  结构相似，易高估，当前不用
CodeBLEU  参考 proxy，当前不用
```

当前只做检索指标：

```text
nDCG@10 / MRR@10 / Recall@100
per-library + P95
```

## 2. W0 评测适配

```text
CoIR / CodeSearchNet-python
ParadeDB BM25
280,310 corpus
1,000 query fixed sample
nDCG@10   0.7714
MRR@10    0.7511
Recall@100 0.9050
```

全量 14,918 条 20 分钟未完成，停止。

状态：

```text
固定 1,000 样本 PASS
官方全量 PARTIAL
```

## 3. W1 库基线

```text
10 主库
17,537 units
coverage 100%
200 条 per-library（10 库 × 20）
file@1 0.675
file@3 0.755
P95    1.89s
```

分库：

```text
scanpy      0.45
anndata     0.35
squidpy     0.20
scvi-tools  0.50
snakemake   0.30
ggplot2     1.00
dplyr       1.00
nf-core/rnaseq 1.00
scrnaseq    0.95
atacseq     1.00
```

状态：

```text
10 库 / 200 条 PASS
规模 50k 未达，不扩
```

## 4. W2 索引完整性

```text
code_symbols 17,537
imports       2,249 total / 525 resolved
cross-file    1,388
coverage      100%
```

延迟：

```text
overall P95 1.89s
scvi-tools P95 2.14s
```

状态：

```text
符号索引 PASS
图覆盖 PARTIAL
P95 部分超标
```

## 5. W3 结构上下文

```text
query-aware repo map
file@1 0.65
file@3 0.90
```

没有完成“对 nDCG/MRR 有正贡献”的 A/B。

状态：

```text
PARTIAL
```

## 6. W4 检索管线

本地真实 PR body：

```text
file@1 0.35
```

CoIR codeRAG adapter A/B 尝试：

```text
5k corpus + 5k embeddings：索引成功
查询：trigram/长代码搜索卡住
未得到 A/B 指标
已停止并清理临时库
```

状态：

```text
BLOCKED
```

原因：

```text
codeRAG 的 trigram/查询路径不适合 CoIR 长代码
需要先优化查询/索引，才能做标准 A/B
```

不能把 BM25 baseline 当作 codeRAG adapter 结果。

## 7. W5 决策

```text
CodeRAG 保持实验功能
不进入正式发布说明
不扩 100 库
不微调
```

理由：

```text
W4 没有标准 A/B
本地真实 query 0.35
W3 未证明正贡献
```

## 8. 计划完成度

| 阶段 | 状态 |
|---|---|
| W0 | 固定样本完成；全量未完成 |
| W1 | 完成 |
| W2 | 部分 |
| W3 | 部分 |
| W4 | 部分/阻塞 |
| W5 | 完成（决策：实验功能） |

## 9. 下一步

```text
只做 W4：CoIR codeRAG adapter A/B
不做 Pass@K/AST/CodeBLEU
不做微调
```
