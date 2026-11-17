# P2 论文工作底稿：Audit-First Scientific Retrieval

> 日期：2026-11-17  
> 状态：研究问题/证据边界，未开写  
> 目标：arXiv 预印本，不投顶会前先固定 claim

---

## 1. 暂定标题

```text
Audit-First Retrieval for Scientific Evidence:
Exposing What Aggregate Recall Hides
```

中文：

```text
面向科学证据的审计优先检索：
聚合召回率掩盖了什么
```

---

## 2. 研究问题

RQ1：

```text
聚合 recall/nDCG 提升时，是否仍存在稳定的子群失败？
```

RQ2：

```text
Audit Record（provenance / facet / claim）能否把这些失败显式暴露出来？
```

RQ3：

```text
反馈式调参和关系图谱，在稀疏科研语料上是改善还是放大偏差？
```

---

## 3. 贡献

```text
C1 审计契约
  Audit Record：provenance / facet / claim / config version

C2 两层失败分析
  exposure bias
  anchor ambiguity

C3 负结果
  关系图谱在本地稀疏图上接近随机
  后置融合均值提升但子群退化

C4 评测反思
  citation coverage != evidence support
  recall-only 不足以说明可审计性
```

---

## 4. 已有证据

### 4.1 基座

```text
S1 50 题，30 dev / 20 held_out
gold ID 覆盖当前语料 49/50
held_out 18/20 有 overlap
```

```text
dev      Recall@10 0.7333  nDCG@10 0.5820
held_out Recall@10 0.8500  nDCG@10 0.5847
```

### 4.2 后置融合 λ=0.1

```text
dev      nDCG +0.0432  CI [0.0087, 0.0862]
held_out nDCG +0.0947  CI [0.0241, 0.1683]
```

但：

```text
8 改善 / 11 不变 / 1 变差
变差样例 gold 3 -> 5，lexical_score=0
```

### 4.3 审计

```text
QA answer:
  claims 7
  cited 7
  citation_coverage 1.0
  verification_ok false
```

结论：

```text
结构覆盖不等于证据支持
```

---

## 5. 实验设计

### E1：recall vs audit

```text
同一批 query
报 recall/nDCG
同时报 provenance/facet/claim audit
```

指标：

```text
audit coverage
audit yield（每 100 query 的异常数）
human review agreement
```

### E2：anchor ambiguity

```text
anchored query -> NDCG/MRR
overview query  -> facet coverage / answer-point recall
```

假设：

```text
overview 题的排序指标方差更大
单 gold sentence 不足以定义正确性
```

### E3：负结果

```text
relation graph v0
feedback λ
```

不作为主方法，作为 failure analysis。

---

## 6. 不能声称

```text
不能说 SOTA
不能说全面审计
不能说关系图谱有效
不能说 λ 普遍提升
不能说已经解决科学证据检索
```

可以声称：

```text
recall 高仍需审计
audit 能暴露 recall 看不到的失败
反馈调参会放大曝光偏差
宽泛题缺少唯一锚点
```

---

## 7. 论文结构

```text
1 Introduction
2 Related Work
3 SciPal Retrieval + Audit Contract
4 Failure Analysis
5 Experiments
6 Negative Results
7 Discussion / Threats
8 Conclusion
```

---

## 8. 需要补的实验

```text
[ ] anchored / overview 分层统计
[ ] 人工复核 20 条
[ ] audit yield 基线
[ ] 与 recall-only 的对照表
[ ] 至少 100 dev（如资源允许）
[ ] 数据/模型许可证说明
```

---

## 9. 风险

```text
样本小
单语料
无独立第二标注者
held_out 只 20 题
收益集中在少数 query
```

处理：

```text
明确写 exploratory
不写 confirmatory
不写 generalization
```

---

## 10. 一句话

```text
这篇论文的核心不是“我们的召回率更高”
而是“我们让检索错误变得可见、可追溯、可审计”
```

## 11. E1 初步结果（2026-11-17）

数据：

```text
S1 50 题
现有 50 条 trace
base ranking, top-10
facet coverage = 词项基线
```

结果：

```text
mean recall@10 0.7800
mean nDCG@10   0.5831
facet covered  30
facet partial  19
facet uncovered 1
high recall (>=0.8) but facet partial 14
```

分层：

```text
dev      30 题  mean recall 0.7333
held_out 20 题  mean recall 0.8500
```

解释：

```text
recall 高不等于 facet 覆盖完整
14/50 题在 recall>=0.8 时仍有缺失 facet
```

限制：

```text
facet 是 lexical baseline
只检查 final anchors
high recall 阈值 0.8 是探索性设定
没有 anchor_type 人工标签
```

所以 E2（anchored vs overview）仍 blocked。

不要写：

```text
审计已经解决漏检
facet coverage 等于答案正确
```

## 12. E2 分析入口（待标注）

先填：

```text
artifacts/s1-failure-taxonomy.csv
  anchor_type:
    entity / paper / measurement / method / overview
```

再运行：

```bash
python scripts/analyze_anchor_split.py --json
```

行为：

```text
未标完 -> ready=false, 返回 1
有非法值 -> invalid, 返回 1
标完 -> 按 anchor_type 输出
  n / baseline_ndcg / fixed_ndcg / delta_ndcg
```

注意：

```text
脚本不会自动生成 anchor_type
也不判断语义
```

## 13. E2 AI 预标注结果（2026-11-17，待人工复核）

标注来源：

```text
anchor_type_source = ai_prelabel
不是人工 gold
```

分组：

```text
entity       6  base 0.6667  fixed 0.7500  delta +0.0833
measurement  5  base 0.4864  fixed 0.4702  delta -0.0162
method       5  base 0.5928  fixed 0.7352  delta +0.1423
overview     4  base 0.5744  fixed 0.7654  delta +0.1910
```

观察：

```text
measurement 组 λ 为负
method / overview 组为正
```

但不能写：

```text
λ 对 method/overview 有效
λ 伤害 measurement
```

因为：

```text
每组只有 4–6 例
anchor 是 AI 预标注
held_out 只 20 题
没有第二标注者
```

状态：`EXPLORATORY`，等人工复核。
