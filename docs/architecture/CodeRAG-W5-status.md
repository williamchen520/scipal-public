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

CoIR codeRAG adapter A/B（小型，1k corpus / 50 query）：

```text
BM25     nDCG@10 0.8621  MRR 0.8357  Recall@100 1.00
codeRAG  nDCG@10 0.6754  MRR 0.6456  Recall@100 0.92
```

结论：

```text
同 corpus 下 codeRAG 明显低于 BM25
不是“没有跑”，是跑了但更差
```

规模限制：

```text
5k corpus 曾因长文本 trigram 卡住
已把 query 截断到 1k、text 相似度截断到 2k
小规模 A/B 可跑
```

状态：

```text
COMPLETE (NEGATIVE)
```

不能把 BM25 baseline 当作 codeRAG adapter 结果；反过来，codeRAG 也没有胜出。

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

## 10. BM25 默认后端（已部署）

```text
ParadeDB pg_search
code_units_bm25 同步 10 个库
SCIPAL_CODE_SEARCH_BACKEND=bm25
code-api 生产已切换
```

验证：

```text
lib_anndata search 200
生产 printenv -> bm25
```

定位：

```text
BM25 是默认 lexical 层
codeRAG 仅保留实验/图导航
```

## 11. BM25 vs codeRAG（200 条）

```text
codeRAG  file@1 0.675  P95 1,886ms
BM25     file@1 0.670  P95 ~110ms
```

分库互补：Python BM25 强，R/NF codeRAG 强。  
R/NF 是 symbol-smoke，不能代表自然语言。

结论：

```text
BM25 默认保留
codeRAG 实验/图导航
hybrid 未验证，不直接上线
```

## 12. Hybrid 实验

```text
dev 200:
  BM25 0.670 / codeRAG 0.675 / hybrid 0.690
offset holdout 188:
  BM25 0.670 / codeRAG 0.617 / hybrid 0.686
```

但生产首次 hybrid 查询 22.4s（模型冷启动），不做默认。

```text
生产默认 BM25
hybrid 可选实验
```

## 13. Zoekt 接入

```text
compose zoekt 服务
code-api mode=regex/symbol
library->repo 白名单
生产 regex 200
```

仍待：

```text
1M 压测
索引盘
Zoekt 正则 P95
```

## 14. 1M synthetic Zoekt 压测

```text
1,000 files × 1,000 functions = 1M units
index 32.2s
shard 87.1 MB
regex P50 19.6ms / P95 38.9ms
```

100k files 通过 Windows bind mount 30min 未出 shard；  
瓶颈是文件数 I/O，不是 unit 数。

结论：1M units 索引/查询可行，但真实 1M 代码库/文件数未验证。

## 15. 1M / 100k files Linux volume

```text
100k files / 1M units
index 15.3s
85 MB
P50 4.4ms / P95 28.3ms
```

Windows bind mount 是瓶颈，不是 Zoekt。  
合成数据，不代表真实质量。

## 16. 1M 真实函数

```text
1,000,000 CodeSearchNet functions
5,001 files
index 164.4s / 573.9MB / 3 shards
P50 190.5ms / P95 1,475.9ms
```

宽正则 P95 接近 2s；真实仓库布局未测。

## 17. W3 repo-map rerank

```text
dev 200:    0.670 -> 0.855
holdout 188: 0.654 -> 0.819
P95 385.9ms
```

生产默认 `bm25_map`；`bm25` 回退。  
只验证 10 库，不宣称普遍提升。

## 18. W2 graph coverage

```text
内部 import coverage 99.4%–100%
4 条内部未解析
外部依赖单独分类
```

旧 525/2249 是外部依赖导致的假缺口。  
W2 完成。

## 19. W0 官方全量（ES BM25）

```text
Elasticsearch 8.15 / _msearch batch=200
14,918 query
90.0s
nDCG@10 0.7757 / MRR 0.7580 / Recall@100 0.9053
```

W0 完成。ParadeDB 全量失败是执行路径问题。
