# S1.1 内部问题集

> 日期：2026-11-14  
> 状态：完成  
> 文件：`eval/s1_internal_questions.jsonl`

---

## 1. 组成

```text
50 questions
  10 papers
  5 questions per paper

factoid        20
method         10
dataset        10
comparison      5
contradiction   5
```

## 2. 论文

```text
paper_import_106459887625  mouse brain atlas
paper_PMC13632651          Acanthamoeba mitochondrial proteome
paper_PMC13632294          theca cell development
paper_PMC13627087          CAR-T in non-oncologic disease
paper_PMC13631190          Elektra/Alien lncRNA
paper_PMC13620059          mRNA-LNP vaccines
paper_PMC13607564          NOS2 regulation
paper_import_15c6a0f864b0  neutrophil proteomics
paper_PMC13615522          Omicron BA.3.2.1 spike
paper_PMC13657230          topical urolithin A
```

## 3. 字段

```json
{
  "question_id": "s1-001",
  "category": "factoid",
  "question": "How many neurons does the mouse brain contain?",
  "gold_paper_id": "paper_import_106459887625",
  "gold_sentence_ids": ["paper_import_106459887625_para_0050_sent_001"],
  "source": "local_corpus"
}
```

## 4. 生成原则

```text
题目来自真实本地句子
不凭空写答案
每个 gold_sentence_id 必须属于 gold_paper_id
题目不复制句子原文
```

## 5. 校验

```text
总数 50
类别分布 20/10/10/5/5
gold sentence 存在且归属正确
```

校验结果：

```text
total 50
bad 0
```

## 6. 用途

S1.2–S1.3：

```text
Evidence Recall@10 / @20
nDCG@10
MRR
```

对：

```text
/api/evidence/search
/api/qa/ask
```

## 7. 注意

```text
这是内部集，不是公共 benchmark
不得用它调参后再当 held-out
后续需要另留 20 题做 held-out
```
