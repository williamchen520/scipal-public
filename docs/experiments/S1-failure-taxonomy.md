# S1.5 失败分类

> 日期：2026-11-15  
> 范围：50 内部问题，sentence evidence 路径  
> 结果：20 misses  
> 结论：主要问题是 paper 级召回缺失，不是 sentence-window

---

## 1. 分类汇总

```text
misses 20 / 50

retrieval_miss       16
paper_sentence_miss   2
ranking_miss          1
context_miss          1
```

定义：

```text
retrieval_miss       gold paper 没有进入 top20 evidence
paper_sentence_miss  paper 进入，但 gold sentence 不在 bundle
ranking_miss         gold sentence 在返回中，但排名 >10
context_miss         gold paragraph 在，gold sentence 不在
```

## 2. 分类别

| 类别 | misses | retrieval | ranking | context | paper_sentence |
|---|---:|---:|---:|---:|---:|
| factoid | 7 | 6 | 0 | 0 | 1 |
| dataset | 6 | 4 | 1 | 0 | 1 |
| method | 3 | 2 | 0 | 1 | 0 |
| comparison | 1 | 1 | 0 | 0 | 0 |
| contradiction | 3 | 3 | 0 | 0 | 0 |

## 3. 典型例子

### dataset

```text
s1-004
Which mouse model was used to study the whole-brain distribution of microglia?
gold paper paper_import_106459887625
返回 paper 数 9
gold paper 不在返回中
```

```text
s1-027
Which vaccine formulation did Ai et al. test?
gold paper paper_PMC13620059
gold paper 不在返回中
```

### contradiction

```text
s1-019
What difficulties does the CAR-T field face in target identification?
gold paper paper_PMC13627087
gold paper 不在返回中
```

```text
s1-020
Why are unintended genetic modifications a safety concern?
gold paper paper_PMC13627087
gold paper 不在返回中
```

### ranking

```text
s1-016
In which clinical setting was CD19-targeted CAR-T evidence reported?
gold sentence rank 14
```

### context

```text
s1-017
Which mouse model was used to test NMDAR CAAR-T cells?
gold paragraph 在，gold sentence 不在
```

## 4. 根因判断

```text
80% misses = retrieval_miss
gold paper 根本没进 top20
```

不是：

```text
sentence-window 截断
window 参数
```

因为 gold paper 都不在候选里，window 没有机会参与。

更像是：

```text
查询词与论文表达不匹配
dataset/contradiction 问题太泛
paper-level 召回不足
section/metadata 路由缺失
```

## 5. 决策

```text
不要调 sentence-window 参数
先把 effort 放在 paper 级召回：
  query expansion
  entity/section routing
  paper-level candidate generation
```

## 6. 后续

```text
1. 修 UnifiedRetriever 的 Chroma/PG 依赖，跑 QA 对照
2. 对 retrieval_miss 做 query 改写实验
3. 对 dataset 问题加 metadata/section 过滤
4. 再评估 window 的 context utility
```

## 7. 文件

```text
eval/results/s1_failure_taxonomy.json
eval/s1_failure_taxonomy.py
```
