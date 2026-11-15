# 0.85 门槛溯源

> 日期：2026-11-15  
> 问题：file@1 ≥ 0.85 是怎么来的？  
> 结论：**本项目自定目标，无外部基准依据；且存在事后设门槛的问题**

---

## 1. 最早出现

提交：

```text
4afaa8e  2026-11-15 16:48
docs: audit code RAG implementation gaps
```

位置：

```text
docs/architecture/CodeRAG-audit.md
验收门槛：
  E3 20 条 held-out：Hit@1 >= 0.85，Hit@5 >= 0.95
```

当时并没有：

```text
外部 benchmark 引用
历史 baseline
用户/SLO 需求
统计功效计算
```

所以它是：

```text
工程愿望值，不是校准过的验收标准
```

## 2. 后来怎么被当成“门槛”

提交：

```text
4a45d57  docs: report code RAG independent holdout honestly
```

这个提交在观察到：

```text
开发集 file@1 0.90
独立 held-out file@1 0.80
```

之后，文档里出现：

```text
file_hit@1 >= 0.85   FAIL (0.80)
file_hit@3 >= 0.95   FAIL (0.85)
```

这是：

```text
看到结果后，把 0.85 写成“门槛”
```

不是事先冻结的验收标准。

## 3. 为什么这个数字有问题

### 3.1 混了不同任务

```text
symbol-smoke       1.00
cross-library      0.80
Python 手工        0.50
真实 PR body       0.35
```

用一个 0.85 同时要求它们，没有意义。

### 3.2 单点绝对值

不同库、不同 query 类型、不同标注难度，file@1 不可直接横比。

### 3.3 没有外部依据

CodeRAG-Bench / RepoBench 评估的是各自数据集/任务，  
没有一个通用的“file@1 ≥0.85 才算 codeRAG 合格”。

### 3.4 事后设门槛

先看到 0.80，再写 0.85，容易变成：

```text
结果不好 -> 把门槛写成刚好高于结果
```

这会破坏评测可信度。

## 4. 应该怎么定

不要一个万能 0.85。按任务分层：

| 任务 | 指标 | 合理目标 |
|---|---|---|
| 已知符号查找 | exact symbol@1 | ≥0.95 |
| 已知符号找文件 | file@1 | ≥0.90 |
| 自然语言找候选 | file@3 / recall@5 | ≥0.80 |
| 自然语言直接 top1 | file@1 | 由产品容忍度定义 |
| 低置信度 | abstain rate | 必须可拒绝 |

原则：

```text
先定用户任务和错误成本
再定指标
最后才定阈值
```

不是先写 0.85。

## 5. 当前可信数字

```text
exact symbol / smoke       1.00
跨库 symbol                0.80
Python 手工                0.50
真实 PR body               0.35
repo map                   0.65
```

结论：

```text
0.85 不是“当前差 0.5 点”的问题
是任务定义混在一起的问题
```

## 6. 建议

```text
1. 废弃“统一 file@1 ≥0.85”门槛
2. 按任务定义 SLO
3. 用相对提升 + 绝对值双门禁
4. 新 held-out 事先冻结
5. 不做事后调门槛
```

## 7. 一句话

```text
0.85 是我们自己写的愿望值
不是行业标准
更不是经过校准的验收线
```
