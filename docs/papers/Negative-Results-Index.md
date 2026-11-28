# 负结果索引

> 日期：2026-11-17  
> 用途：论文 failure analysis、避免重复试错、对外诚实说明

---

## NR1：关系图谱在本地稀疏图上接近随机

```text
edges 338,581
papers evaluated 20
Recall@10 0.0000
MRR 0.0246
```

结论：

```text
v0 没有超过随机
不接主链路
```

原因：

```text
本地 papers 13,262
引用大量指向外部文献
新文献/跨域图信号稀薄
```

状态：`FROZEN`

---

## NR2：citation DOI 截断

```text
原始 exact DOI join 63
prefix hits 175
```

修复后：

```text
DOI updates 32,101
prefix hits 2,324–2,898（不同阶段）
exact join 仍 62–63
```

结论：

```text
解析 bug 可以修
本地图覆盖不足不能靠修 DOI 解决
```

---

## NR3：后置融合均值提升但子群退化

```text
8 改善 / 11 不变 / 1 变差
```

变差：

```text
gold rank 3 -> 5
gold lexical_score = 0
```

结论：

```text
全局 λ 不是普遍安全
收益集中在少数 query
```

状态：`CANDIDATE`，未接基座

---

## NR4：citation coverage ≠ evidence support

```text
claims 7
cited 7
citation_coverage 1.0
verification_ok false
```

结论：

```text
每条 claim 有 citation
不等于 citation 支持 claim
```

状态：`RECORDED`，已进入 claim audit

---

## NR5：gold 与语料 ID 不一致

```text
seed_100: para_paper_...
当前 trace: paper_...
overlap queries: 0
```

处理：

```text
改用 S1
50 题 / 49 gold 覆盖
```

结论：

```text
评测集必须和当前语料同版本
否则 0 分不是算法结论
```

---

## NR6：反馈回路的两层退化

```text
第一层：曝光偏差
第二层：锚点缺失
```

结论：

```text
反馈只能优化被看见的样本
宽泛题没有唯一 gold
```

状态：`RECORDED`，影响后续评测设计

---

## 使用规则

```text
论文中必须引用这些负结果
不能只报正结果
不能把失败实验从仓库删掉
```
