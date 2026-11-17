# 检索 Trace（P1）

> 日期：2026-11-17  
> 状态：旁路记录，默认关闭  
> 原则：不改排序，只记录可复现输入

---

## 1. 启用

```text
SCIPAL_RETRIEVAL_TRACE=1
SCIPAL_RETRIEVAL_TRACE_PATH=logs/retrieval-traces.jsonl
```

默认关闭。

---

## 2. 记录字段

```text
trace_id
timestamp_unix
query
config_id
config
  backend / lexical_weight / paragraph_weight / section_boost
  top_k / paragraph_top_k / sentence_top_k / rerank_pool
pool
  sentence_id / para_id / paper_id
  lexical_score / paragraph_prior
  lexical_rank / paragraph_rank
final
  rerank score + anchor metadata
latency_ms
```

`config_id` 是配置的 sha256 前缀，用于版本对齐。

---

## 3. 边界

```text
不改排序
不写数据库
不参与在线决策
只追加 JSONL
```

---

## 4. P2a 已完成

现在 trace 的 pool 包含：

```text
rerank_score for every pooled candidate
```

实现方式：

```text
reranker.rerank(... top_k=len(pool))
```

只多记录分数，不改变 top-k 输出。

## 5. P2b parity

```text
scripts/retrieval_lab.py
  replay: pool + rerank_score -> final order
  parity: replay == trace.final
```

边界：

```text
不调用 DB / embedding / reranker
只读 trace
```

命令：

```bash
python scripts/retrieval_lab.py --trace logs/retrieval-traces.jsonl
```

当前测试是 synthetic trace；还没有真实 trace parity。

---

## 6. 下一步

```text
1. 用真实检索跑一批 trace
2. 跑 parity，必须 100% 通过
3. 再做参数消融
```

在真实 parity 通过前，不调参、不接基座。

## 7. 真实 parity（2026-11-17）

```text
app rebuilt with SCIPAL_RETRIEVAL_TRACE=1
5 evidence queries
5 traces
```

结果：

```text
traces=5
parity_ok=5
parity_rate=1.0
```

结论：

```text
Lab replay 能复现基座 final order
可以进入参数消融
```

仍未做：

```text
评测集指标
参数搜索
候选上线
```

```text
trace 目前是采样/实验状态，不保证长期开启
生产开启前要加轮转和保留策略
```

## 8. P3 被评测集卡住（2026-11-17）

真实 trace：

```text
30 gold queries
30 traces
parity 30/30 = 1.0
```

但指标为 0，原因不是检索：

```text
gold evidence:  para_paper_..._sent_...
trace anchor:   paper_..._sent_...
overlap queries: 0
```

这是**评测集 ID 与当前语料不一致**，不是排序差。  
Lab 现在显式返回：

```text
aligned=false
queries_with_id_overlap=0
```

并拒绝输出指标。

结论：

```text
P3 参数消融被阻塞
先重建 gold 与当前语料的 ID 对齐
不能把 0 分当算法结论
```

## 9. P3 首个真实结果（S1，2026-11-17）

评测集：

```text
eval/s1_internal_questions.jsonl
50 questions
30 dev / 20 held_out
gold ID 覆盖当前语料 49/50
```

参数量：

```text
lambda = 0.1
mu     = 0.0
post-rerank blend only
```

### dev

```text
baseline: nDCG@10 0.5820  MRR 0.5337  Recall@10 0.7333
fixed:    nDCG@10 0.6252  MRR 0.5909  Recall@10 0.7333
delta:    +0.0432
95% CI:   [0.0087, 0.0862]
positive queries: 20%
```

### held_out（只用一次）

```text
baseline: nDCG@10 0.5847  MRR 0.5020  Recall@10 0.8500
fixed:    nDCG@10 0.6794  MRR 0.6113  Recall@10 0.9000
delta:    +0.0947
95% CI:   [0.0241, 0.1683]
positive queries: 40%
```

结论：

```text
候选配置值得人工评审
不是“已验证可上线”
```

限制：

```text
held_out 只有 20 题
18/20 有 ID overlap
只验证 post-rerank blend
没有测 pre-rerank 融合权重
没有延迟/成本对比
收益集中在少数 query
```

下一步：

```text
人工复核 held_out 错误样例
决定是否在独立 PR 中把该后置参数写入基座
不做自动热更新
```

## 10. Held-out 误差审阅（2026-11-17）

20 题：

```text
改善 8
不变 11
变差 1
```

变差样例：

```text
Which serum panel was used for the first sample panel?
gold rank: baseline 3 -> fixed 5
gold lexical_score = 0.0
```

原因：

```text
lexical boost 抬高了有词面匹配但非 gold 的候选
后置融合不是普遍安全
```

判断：

```text
λ=0.1/μ=0 是候选，不是默认值
需要人工复核错误样例和领域分层
```

不接基座。
