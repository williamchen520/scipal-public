# S3 数据质量与产品收口

> 日期：2026-11-15  
> 状态：已完成  
> 目标：先查数据/索引质量，再做产品收口

---

## 1. 阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| S3.A | paper → sentence 选择器 | below threshold |
| S3.B | 数据/索引质量审计 + rerank 修复 | done |
| S3.C | 产品功能收口 | done |

---

## 2. S3.A 结论

```text
v1.1 dev R@10 0.7000 -> 0.7333 (+3.33pt)
latency 2.39x
nDCG 0.7903 -> 0.7802
未达 +5pt / <2x
默认关闭
```

只新增 `s1-004` 一个 hit。

## 3. S3.B 结果

```text
索引 100% 覆盖
根因: pool 顺序 + rerank max_items=40 截断
修复: pool 按 score 排序
v1.1 R@10 0.68 -> 0.84
```

## 4. S3.B 数据/索引质量

检查：

```text
sentence search_vector 覆盖率
paragraph/section 标签质量
paper 候选缺失原因
FTS 语言配置
重复论文 duplicate_of
```

产出：

```text
缺失率
错误标签样例
对 recall 的影响估计
```

## 4. S3.C 产品收口

结果：

```text
默认 sentence 路径
实验开关全关
19 tests passed
291 routes
```

## 5. S3.C 产品收口 原计划

在数据质量结论之后：

```text
默认检索路径
已知限制文档
回归测试
```

## 5. 不做

```text
不再堆 quota / cue
不用 v1 与 v1.1 跨版本比较算法
```
