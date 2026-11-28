# CodeRAG W0：CoIR 基线

> 日期：2026-11-15  
> 状态：完成 200 query 子集；不是官方全量分数  
> 结论：BM25 在该子集 nDCG@10 0.8796；0.85 不是 universal 门槛

---

## 1. 数据

```text
CoIR / CodeSearchNet-python
license: CoIR Apache-2.0
queries: 280,652
corpus: 280,310
test qrels: 14,918
```

本次：

```text
200 条 test query
280,310 全量 corpus
seed 17
```

不是官方全量 14,918 条分数。

## 2. 结果

| 指标 | 值 |
|---|---|
| nDCG@10 | 0.8796 |
| MRR@10 | 0.8571 |
| Recall@100 | 0.9700 |

BM25：

```text
k1=1.5, b=0.75
```

## 3. 子集效应

同一脚本用 20k 随机 corpus：

```text
nDCG@10 0.9507
MRR@10  0.9425
```

说明：

```text
小 corpus 会虚高
必须用全量 corpus 或固定 hard negatives
```

## 4. 这组数字怎么用

```text
可以：作为 W0 BM25 baseline
不可以：当 CoIR 官方全量分数
不可以：和 codeRAG 本地 PR 0.35 横比
```

任务不同：

```text
CoIR/CodeSearchNet-python：自然语言 -> 函数
本地 PR body：开发任务 -> 仓库文件
```

## 5. 1,000 条尝试（未完成）

尝试：

```text
1000 queries / 280,310 corpus / naive Python BM25
```

结果：

```text
25 分钟未完成，已停止
```

结论：

```text
naive Python BM25 不可扩展
W0 扩到 1000/全量 test 需要 Postgres FTS / ParadeDB / Lucene
```

当前可信基线仍是 200 条全量 corpus。

### Postgres FTS 尝试（也失败）

```text
280k corpus 载入 + GIN 索引：可行
AND 8 词：20 条 query 全部空结果
OR 32 词：约 12s/query
1000 条 -> 数小时，不可接受
```

结论：

```text
不是 PostgreSQL 不行
是当前 query 构造/评估器不适合长代码 query
需要 ParadeDB BM25 / Lucene / 专用 IR
```

临时表已删除，未写入产品数据。

## 6. 对 0.85 的意义

```text
BM25 在这个函数级子集已经 0.8796
本地真实 PR 只有 0.35
```

所以：

```text
0.85 不是通用标准
任务/数据集不同，数值不可比
```

## 7. 下一步

```text
1. 跑官方 14,918 test（或明确采样方案）
2. 接入 codeRAG 检索器做同 corpus A/B
3. 本地 per-library 用 nDCG/MRR/Recall，而不是 file@1
4. 固定 split
```

## 7. 复现

```text
pip install datasets==5.2.0
HF_HOME=G:/hf_cache python -m eval.code_rag_stack.coir_subset --corpus 300000
```

## 8. 文件

```text
eval/code_rag_stack/coir_subset.py
eval/code_rag_stack/coir_csn_python_fullcorpus.json
eval/code_rag_stack/coir_csn_python_subset.json
```

## 9. 参考

- [CoIR](https://github.com/CoIR-team/coir)
- [CodeSearchNet](https://arxiv.org/abs/1909.09436)

## 10. ParadeDB BM25

```text
CoIR / CodeSearchNet-python
280,310 corpus
1,000 query fixed sample
```

结果：

```text
nDCG@10   0.7714
MRR@10    0.7511
Recall@100 0.9050
load      6.2s
query     64.1s
```

完整 14,918 条跑 20 分钟未完成，已停止；不冒充官方全量。

对比：

```text
Python BM25 200 query  nDCG@10 0.8796
ParadeDB 1000 query    nDCG@10 0.7714
```

引擎/样本不同，不能直接横比；ParadeDB 是可扩展路径。

### 文件

```text
eval/code_rag_stack/coir_paradedb.py
eval/code_rag_stack/coir_csn_python_paradedb_1000.json
eval/code_rag_stack/coir_csn_python_paradedb_20.json
```

## 11. 官方全量 14,918（4 线程）

```text
ParadeDB 4 workers
14,918 query
35 分钟未完成
已停止
```

结论：

```text
官方全量在当前实现下仍不可用
1,000 fixed sample 是当前上限
不冒充官方 leaderboard
```

## 12. query 截断 + 5s timeout

```text
1,000 query: 50.8s, 0 timeout
14,918 query: >100min，停止
```

线性外推约 13 分钟，但实际失败：

```text
query 成本是重尾分布
单条长 query 会拖死全量
```

GPU 对 BM25 无效；只对 embedding 有用。

## 13. term_cap=64 负结果

```text
1,000 query: 51.6s, 0 slow
nDCG@10 0.9014
```

全量：

```text
50 分钟
pg_stat_statements 仅 20 calls
mean 6.1s/query
停止
```

结论：

```text
term_cap 不能救全量
ParadeDB 对该 query 分布仍过慢
需要换引擎或接受 1,000 样本
```

## 14. Elasticsearch BM25 官方全量

```text
Elasticsearch 8.15
280,310 corpus
14,918 query
_msearch batch=200
load 22.4s
query 90.0s
```

结果：

```text
nDCG@10    0.7757
MRR@10     0.7580
Recall@100 0.9053
```

结论：

```text
官方全量完成
1.5h 约束满足
W0 收口
```

之前 ParadeDB 全量失败是 per-query 执行路径问题，不是 BM25 本身。
