# S1 评测标签与 Gold Sentence 对齐审计

> 日期：2026-11-15  
> 范围：50 内部问题 + 20 个 retrieval miss  
> 结论：0.60 大部分是真 miss；最多 2 个 false negative 可修正，3 个问题缺上下文

---

## 1. 结构校验

```text
questions          50
gold sentence 存在  50
gold 归属正确       50
失败                0
```

结构层面没有坏标签。

## 2. 30 个 hit 的 gold 质量

```text
30 个 hit
30 个 gold sentence 都能回答题目
```

但有 4 个问法/ gold 不够精确：

```text
s1-024  "distinct regulatory pattern" 没有直接比较
s1-026  "improve" 与 gold 的 "allows/boosting" 不完全一致
s1-043  问 "which serum panel"，gold 描述的是 26 sera 的队列
s1-035  gold 是带引用编号的片段，语义不完整
```

这些不影响 hit，但影响答案质量。

## 3. 20 个 miss 的归因

```text
true_retrieval_miss        16
gold_too_narrow / FN        1
question ambiguous           3
```

### 3.1 真 miss（16）

```text
s1-002 六种 modulatory neuron
s1-004 Cx3cr1-GFP 小鼠模型
s1-005 LHA 中间段
s1-009 Student's t-test
s1-017 NMDAR CAAR-T 小鼠模型
s1-018 uPAR 随年龄增加
s1-019 CAR-T target identification 困难
s1-020 非预期基因修饰的安全性
s1-027 Ai et al. 冻干 Omicron 疫苗
s1-036 中性粒细胞分子理解缺口
s1-037 flow + MS workflow
s1-038 单中性粒细胞 >1100 proteins
s1-039 颗粒蛋白丰度
s1-040 小细胞单细胞蛋白组限制
s1-041 BA.3.2.1 decouple
s1-049 8 周试验涂抹方式
```

返回的句子与 gold 主题不同，不能算 gold 错。

### 3.2 Gold 过窄 / false negative（1）

```text
s1-046
What functions does skin serve as a barrier?
```

gold：

```text
barrier against injuries, UV light, and pathogens
```

返回：

```text
physical barrier / immune organ / water retention / temperature regulation
```

返回句也正确回答了“barrier functions”。  
这是 **gold 只收了一个句子** 导致的 false negative，不是检索错。

### 3.3 问题缺上下文 / 问法不匹配（3）

```text
s1-016  In which clinical setting was CD19-targeted CAR-T evidence reported?
         gold: "refractory cases"；返回: SLE/UC/autoimmunity
         问法 "clinical setting" 与 gold 不对齐

s1-021  What has dysregulation of these processes been associated with?
         "these processes" 没有 antecedent；gold 指 cardiac
         返回了其他论文的 dysregulation，不能判定为 gold 错

s1-025  What do these findings suggest about lncRNAs?
         "these findings" 没有 antecedent；gold 指 cardiac development
         返回了泛 lncRNA 定义/免疫，不能判定为 gold 错
```

## 4. 指标影响

严格原口径：

```text
full 50 Recall@10  0.6000
dev 30 Recall@10   0.6000
```

只修正明确 false negative（s1-046）：

```text
full 50 Recall@10  0.6200
dev 30 Recall@10   0.6333
```

再把 s1-016 视为 acceptable alternative：

```text
full 50 Recall@10  0.6400
dev 30 Recall@10   0.6667
```

上限也远没有到“标签坏了”的程度。

## 5. 判断

```text
0.60 不是标签腐败
大多数 miss 是真的检索 miss
最多 2 个 false negative 可修正
3 个问题需要补上下文
```

不要直接把 0.60 改写成 0.67。

## 6. 建议

### 6.1 保留严格指标

```text
strict Recall@10 = 主指标
adjudicated Recall@10 = 辅助指标
```

### 6.2 建 v1.1，不覆盖 v1

```text
s1-046 增加 acceptable_sentence_ids
s1-016 增加 acceptable_sentence_ids 或改写问题
s1-021/025 补 paper/context 或标记 ambiguous
```

### 6.3 问题写法

```text
避免 "these processes" / "these findings"
改成 "In the Elektra study, ..." 或 "In this paper, ..."
```

## 7. 结论

```text
gold sentence 结构正确
语义大部分正确
真正的标签问题约 1 个明确 FN + 3 个上下文问题
0.60 主要是检索能力，不是评测集造假
```

## 8. 文件

```text
eval/s1_label_audit.py
eval/results/s1_label_audit_raw.json
eval/results/s1_label_audit.json
```
