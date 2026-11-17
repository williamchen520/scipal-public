# SciNet-lite 本地 pilot

> 日期：2026-11-17  
> 状态：citation context 抽取完成  
> 用途：单人本地算法验证，不做数据集分发

---

## 1. 借鉴 SciNet 的哪一部分

SciNet 的三层：

```text
Ego-centric  novelty / disruption
Pair-wise    citation sentiment / co-mention
Path-wise    lineage
```

本 pilot 只做最底层：

```text
citation context 抽取
```

因为 pair-wise 情感、co-mention、path 都依赖“引用发生在哪句话”。

---

## 2. 没有做什么

```text
没有导入 2.69 亿篇 OpenAlex
没有跑 SciNet 全量 benchmark
没有训练情感分类器
没有生成 novelty/disruption 分数
没有把 citation sentiment 当论文真假
```

---

## 3. 当前实现

```text
scripts/build_citation_contexts.py
```

输入：

```text
scipal_rebuild.citations
scipal_rebuild.paragraphs
```

方法：

```text
识别 [n] / [1,3-5]
ref_number -> citations
取命中句 + 前后窗口
sentiment = unknown
```

输出：

```text
artifacts/scinet-lite-contexts.jsonl
```

字段：

```text
citation_id
citing_paper_id
ref_number
cited_doi
cited_title
context
sentence
char_start / char_end
section
method
sentiment
```

---

## 4. 实测

```text
papers=10
contexts=140
```

样例：

```text
Convenience ... appreciated by consumers [9].
The lack ... are beneficial for businesses [51].
```

说明：

```text
括号编号引用可以稳定抽取
author-year 引用还没覆盖
superscript 编号还没覆盖
```

---

## 5. 下一步

```text
1. 人工标 50 条 supportive / critical / neutral
2. 测规则基线
3. 再决定是否用 LLM 标注
4. 做 co-mention
5. 做 lineage
```

在有人工标签前：

```text
只能说“抽到了上下文”
不能说“能判断引用情感”
```

## 6. 人工标注工作表

```text
python scripts/sample_citation_contexts.py --limit 50
-> artifacts/scinet-lite-labeling.csv
```

当前：

```text
input=140
sampled=50
```

列：

```text
citation_id / sentence / context / section
sentiment（待填）
notes（待填）
```

标注值只能是：

```text
supportive
critical
neutral
```

不要修改 context/sentence；那是证据。

标注完成前不跑“准确率”。
