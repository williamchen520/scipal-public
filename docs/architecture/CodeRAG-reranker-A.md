# CodeRAG A：代码感知 reranker 负结果

> 日期：2026-11-15  
> 状态：否决；不部署  
> 结论：现有通用 cross-encoder 在严格自然语言 held-out 上不如 baseline

---

## 1. 评测集

### 简单集 e3_rerank_holdout_20

query 基本等于 process 名：

```text
baseline file@1 1.00
```

太简单，不能用于验收。

### 严格集 e3_rerank_hard_20（自然语言）

```text
remove sequencing adapters
align spliced reads to genome
quantify transcript abundance
...
```

baseline：

```text
file@1 0.45
file@3 0.50
symbol@1 0.45
```

## 2. 结构化 cross-encoder

输入只给：

```text
query
symbol
path
unit_type
```

模型：

```text
G:/models/bge-reranker-base
```

结果：

```text
file@1 0.40
file@3 0.50
```

比 baseline 更差。

## 3. 之前的结果

```text
snippet 输入 reranker: file@1 0.35
```

## 4. 结论

```text
A 不可行（用现有通用 reranker）
不是“rerank 没价值”
而是：
  候选/特征不含代码语义
  通用英文 reranker 不懂 nf-core/Scanpy 任务
  20-40 条标签不足以训练代码感知排序器
```

## 5. 决策

```text
不部署 reranker
不继续在 hard set 上调权重
若继续 A，需要：
  代码领域训练数据
  代码感知特征/模型
  新的独立 held-out
```

## 6. 文件

```text
eval/code_rag_stack/e3_rerank_holdout_20.json
eval/code_rag_stack/e3_rerank_hard_20.json
eval/code_rag_stack/e3_rerank_hard_20_baseline.json
eval/code_rag_stack/e3_rerank_hard_20_rerank.json
```
