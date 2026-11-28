# CodeRAG Python 自然语言诊断

> 日期：2026-11-15  
> 状态：未解决；FTS 尝试否决  
> 结论：Python docstring 查询的失败不是再加一个 lexical 通道能解决

---

## 1. 基线

```text
10 库 × 10 条 = 100
Python 5 库 × 10 = 50
```

Python：

```text
file@1 0.30–0.50
file@3 0.50–0.70
symbol@1 0.00–0.20
```

R/Nextflow：

```text
file@1 1.00
但 query 基本是符号拆词，不是自然语言
```

## 2. 失败样本

```text
“Add an embedding to the module”
  expected add_embedding
  top: src/scvi/nn/_embedding.py

“Either retrieve result from cache, or run job with given function”
  expected acached_or_run
  top: src/snakemake/jobs.py
```

问题：

```text
docstring 描述的是“行为”
expected 是一个具体实现符号
两者不是唯一映射
```

## 3. FTS 尝试

加 `code_units.search_vector`（symbol+text）和 GIN。

### AND

```text
plainto_tsquery -> 长 query 几乎无命中
指标不变
```

### OR

```text
to_tsquery('term1 | term2')
召回增加
file@1 仍 0.30–0.50
```

## 4. 结论

```text
FTS 不是瓶颈
候选里有相关文件，但 expected symbol 不是唯一合理解
继续调 lexical 权重会过拟合
```

更根本的问题：

```text
docstring query 本身不是“用户真实 query”
gold 是“实现函数”，但 docstring 可能对应多个实现
```

## 5. 决策

```text
不合并 FTS 代码
不继续调 boost
不把 docstring 自动集当最终 gold
```

下一步：

```text
1. 人工抽检 20 条 Python query
2. 用真实 issue/commit/usage 生成 query
3. 多解时允许 alternative paths
4. 固定新 held-out 后再评估
```

## 6. 影响

```text
S1 基础设施完成
S1 Python 自然语言质量未完成
不扩 100 库
```
