# 检索失败分类工作表（S1 held-out）

> 日期：2026-11-17  
> 状态：待人工标注  
> 数据：S1 held-out 20 题  
> 文件：`artifacts/s1-failure-taxonomy.csv`

---

## 1. 为什么要这张表

调参之前必须先知道：

```text
失败发生在哪一层
是 query 类型问题，还是索引/过滤/排序问题
```

没有 failure taxonomy，LLM 诊断只能编根因，BO 只能对着数字过拟合。

---

## 2. 列

```text
question_id / question
query_type      待填
anchor_type     待填
gold_cardinality 自动 single/multi
failure_type    待填
baseline_ndcg / fixed_ndcg / delta
gold_rank_base / gold_rank_fixed
gold_in_pool
gold_lexical_rank
gold_paragraph_rank
gold_rerank_score
notes
```

`query_type` 和 `failure_type` 必须人工填，不自动生成。

---

## 3. anchor_type 可选值

```text
entity
paper
measurement
method
overview
```

定义：

```text
entity       具体基因/蛋白/疾病/材料
paper        具体论文
measurement  具体指标/数值/panel
method       具体步骤/参数/材料
overview     机制综述、领域总览、总体判断
```

## 4. gold_cardinality

```text
single       只有一个 gold evidence
multi        多个 gold evidence
facet-set    需要按方面覆盖（人工改成这个值）
```

脚本只自动填 `single/multi`；`facet-set` 需要人工改。

## 5. query_type 可选值

```text
factoid
comparative
mechanistic
methods
refutation
recent
```

定义：

```text
factoid      单点事实
comparative  两个对象/方法比较
mechanistic  机制/通路解释
methods      实验步骤、材料、参数
refutation   反驳/局限/争议
recent       新文献、时间敏感
```

---

## 6. failure_type 可选值

```text
lexical_miss
vector_miss
filter_too_strict
rerank_miss
domain_shift
index_missing
```

判定：

```text
lexical_miss      gold 不在 lexical top-k
vector_miss       gold 不在候选池
filter_too_strict gold 被过滤规则排除
rerank_miss       gold 在 pool 但被 rerank 排到 top-k 外
domain_shift      query 与语料领域不匹配
index_missing     gold 根本不在当前库
```

可组合，用 `+`，如：

```text
vector_miss+index_missing
```

---

## 7. 当前分布

```text
20 题
8 改善
11 不变
1 变差
```

零变化也要标：

```text
零变化不代表没失败
可能 baseline 和 fixed 都没召回 gold
```

---

## 8. 标注后做什么

```text
1. 统计 failure_type 分布
2. 看每类对应的参数方向
3. 只对样本足够的类别生成候选
4. 不足 5 例的类别不调参
```

在此之前：

```text
不写 LLM 诊断 prompt
不跑 BO
不接基座
```

## 10. anchor_type_source

```text
人工 -> human
AI 预标注 -> ai_prelabel
未标 -> 空
```

只有 `human` 才能作为论文金标准。

## 11. 标注表必须与结果表分离

不要在这个 failure taxonomy 表上做 anchor 标注：

```text
它含 baseline/fixed/delta/gold rank
标注者会看到实验结果
```

正确入口：

```text
eval/annotations/s1_anchor_sheet.csv
```

只含：

```text
question_id
question
anchor_type
anchor_type_source
annotator
notes
```

生成：

```bash
python scripts/make_anchor_sheet.py
```

分析：

```bash
python scripts/analyze_anchor_split.py --require-human
```

`failure taxonomy` 只作为 metrics 输入，按 `question_id` join。
