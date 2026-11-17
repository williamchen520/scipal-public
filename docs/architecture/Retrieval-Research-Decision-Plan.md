# 检索研究：决策与执行计划表

> 日期：2026-11-17  
> 适用：Solo / 当前 SciPal 检索线  
> 目的：把今天冻结的、推迟的、候选的、下一步要做的分开，防止重复打开已关闭的问题

---

## 1. 状态图例

```text
DONE        已完成
FROZEN      已冻结，不继续投入
DEFERRED    方案保留，暂不实施
CANDIDATE   有正收益证据，但未接基座
NEXT        下一步
BLOCKED     被数据/前置条件阻塞
```

---

## 2. 今天的决策

| ID | 决策 | 状态 | 依据 | 下一步 |
|---|---|---|---|---|
| D1 | 原始基座检索不改，不做实验田 | FROZEN | 防止实验破坏生产 | 实验只在 scripts/Lab |
| D2 | 关系图谱方案冻结 | FROZEN | 5 域稀疏、无亿级冗余、慢信号、补图不解决信噪比 | 保留 scripts 记录 |
| D3 | 关系算法不接主链路 | FROZEN | v0 link prediction Recall@10=0，MRR≈随机 | 边界测试守住 |
| D4 | data_sandbox 作为插件默认加载 | DONE | 可禁用/删除，核心可启动 | 新功能继续插件化 |
| D5 | 检索 trace P1 + parity P2 | DONE | 50/50 parity，S1 | 保持默认关闭/实验 |
| D6 | post-rerank λ=0.1 候选 | CANDIDATE | S1 held-out nDCG +0.0947，CI 不跨 0 | 人工复核，不自动接 |
| D7 | LLM 诊断 vs BO 混合方案 | DEFERRED | 数据不足，诊断未验证 | 等触发条件 |
| D8 | 反馈退化有两层：曝光偏差 + 锚点缺失 | RECORDED | 8/11/1 与变差样例 | 评测按锚点拆分 |
| D9 | 不用全局 λ 调宽泛题 | FROZEN | 宽泛题无唯一 gold | 先做 facet coverage |
| D10 | 不自动热更新/不自动上线 | FROZEN | 任何来源候选都要闸门 | 人工审批 |

---

## 3. 当前系统边界

```text
基座检索          不改行为
trace             旁路，默认关闭
Lab               只读 trace，不调 DB/embedding/reranker
关系图谱          scripts-only
data_sandbox      插件，默认加载
引用完整性        插件，默认关闭
```

---

## 4. 执行计划

### P0：失败分类（当前）

- [ ] 人工标完 `artifacts/s1-failure-taxonomy.csv` 的 20 行
- [ ] 填 `query_type`
- [ ] 填 `anchor_type`
- [ ] 填 `failure_type`
- [ ] `gold_cardinality` 为 `multi` 的，确认是否改为 `facet-set`

### P1：按锚点拆分评测

- [ ] `anchored` 题：看 NDCG / MRR
- [ ] `overview` 题：看 facet coverage / answer-point recall
- [ ] 分别统计，不再只看总体均值
- [ ] 至少 5 例/类才允许调参

### P2：候选验证

- [ ] 人工复核 9 个非零变化样例
- [ ] 检查 λ 是否只对 anchored 题有效
- [ ] 对 overview 题禁用全局 λ
- [ ] 决定是否单独 PR 接入后置参数

### P3：诊断

- [ ] 写确定性 failure taxonomy 规则
- [ ] 人工标 50 个 bad case
- [ ] 测 LLM 诊断 accuracy
- [ ] 诊断不达标，不生成候选

### P4：BO（最后）

- [ ] dev ≥100
- [ ] held_out ≥30
- [ ] 只调 2–3 个连续参数
- [ ] 多目标约束

---

## 5. 现在不要做

```text
不要重新打开关系图谱
不要跑 BO
不要用全局 λ 调 overview 题
不要让 LLM 直接改参数
不要自动上线
不要用 LLM 生成 gold
不要把 0 分当算法结论
```

---

## 6. 回看触发条件

```text
[ ] S1 dev >=100
[ ] held_out >=30
[ ] 3 类 query_type 各有 >=5 例
[ ] failure taxonomy 已跑通
[ ] LLM 诊断 precision 可接受
[ ] 锁定 2–3 个连续参数
```

未满足前：

```text
LLM 诊断 / BO 保持 DEFERRED
```

---

## 7. 相关文档

- [检索 Trace](Retrieval-Trace.md)
- [配置优化评估](Retrieval-Config-Optimization-Evaluation.md)
- [失败分类](Retrieval-Failure-Taxonomy.md)
- [关系感知 ADR](Relation-Aware-Retrieval-ADR.md)
- [插件契约](Plugin-Contract.md)

---

## 8. 一句话

```text
今天最重要的不是又加了一个算法
而是确认了：
  反馈回路会放大曝光偏差
  宽泛题没有唯一锚点
  所以先拆任务，再谈调参
```

---

## 9. 审计优先（2026-11-17 追加）

```text
主目标从“提高召回”转为“每次检索可审计”
反馈/BO 只增加策略灵活性
不能取消 provenance / claim-evidence / 版本 / 回滚
```

新增：

```text
services/audit/retrieval_audit.py
docs/architecture/Audit-First-Retrieval.md
```

下一步：

```text
P1 evidence/search?audit=1 可选返回 audit
P2 全量 provenance 校验
P3 facet / claim coverage
P4 审计异常队列
```
