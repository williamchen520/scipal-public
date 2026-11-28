# 检索配置优化：LLM 诊断 vs 贝叶斯优化

> 日期：2026-11-17  
> 状态：**DEFERRED / 方案记录**  
> 结论：混合路线方向正确，但当前不实施；先完成确定性诊断与评测数据

---

## 1. 当前事实

已完成的实验：

```text
trace：可用
parity：50/50 = 1.0（S1）
评测集：S1 50 题，30 dev / 20 held_out
已验证参数：post-rerank blend λ=0.1 / μ=0
```

S1 held-out：

```text
nDCG@10  0.5847 -> 0.6794
MRR      0.5020 -> 0.6113
Recall   0.8500 -> 0.9000
95% CI   [0.0241, 0.1683]
```

但：

```text
20 题 held-out
18/20 有 ID overlap
8 改善 / 11 不变 / 1 变差
只验证 1 个后置参数
```

结论：

```text
有正收益证据
不足以支撑多参数自动搜索
```

---

## 2. 方案对比

评分是定性判断，不是实验测量。

| 维度 | LLM 诊断生成 | 贝叶斯优化 | 更合适 |
|---|---|---|---|
| 理解 bad case 语义 | 强，但可能编根因 | 不懂语义 | LLM |
| 连续数值寻优 | 一般 | 强 | BO |
| 离散/开关参数 | 天然适合 | 可做但需编码 | LLM/规则 |
| 路由规则 | 可提出 | 很难 | 规则 + LLM 提议 |
| 可解释性 | 有理由，但不保证正确 | 只有数值/不确定性 | LLM |
| 稳定性 | 较低，受采样影响 | 较高 | BO |
| 过拟合风险 | 有，会追指标 | 有，会利用噪声 | 都要防 |
| 数据要求 | 可少样本定性 | 需要足够观测 | LLM 低，BO 高 |
| 算力/成本 | token 成本 | 评测成本为主 | 视规模 |
| 审计性 | 理由可记录 | 试验记录清晰 | 两者都需要 |
| 当前适配度 | 中，缺诊断评测 | 低，数据不足 | **都暂缓** |

---

## 3. 关键修正

不建议：

```text
LLM 做主链路
BO 做子模块
```

建议：

```text
规则/确定性诊断
  -> LLM 只生成结构化假设
  -> BO 只做局部连续参数精加工
  -> 统一评测闸门
```

原因：

```text
LLM 的解释不等于正确诊断
BO 的数值最优不等于业务有效
两者都会过拟合评测集
```

---

## 4. 三层结构

### 第一层：确定性诊断

```text
query_type:
  factoid / comparative / mechanistic / methods / refutation / recent

failure_type:
  lexical_miss
  vector_miss
  filter_too_strict
  rerank_miss
  domain_shift
  index_missing
```

判定依据：

```text
gold 是否在 lexical top-k
gold 是否在 vector top-k
gold 是否被 filter 掉
gold 是否进 pool 但 rerank 掉
```

这一层不需要 LLM。

### 第二层：LLM 结构化假设

固定 JSON：

```json
{
  "case_type": "refutation",
  "failure_type": "rerank_miss",
  "evidence_trace_ids": ["..."],
  "param": "lambda",
  "direction": "increase",
  "max_delta": 0.05,
  "expected_effect": "...",
  "confidence": 0.6
}
```

硬约束：

```text
param 必须在 allowlist
delta 必须在边界内
一次只改 1 个参数
必须引用 trace id
未知参数直接拒绝
```

LLM 不是裁判，只是候选假设生成器。

### 第三层：BO 局部精加工

启用条件：

```text
参数锁定为 2–3 个连续变量
dev 至少 100 题
已有确定性诊断分层
baseline parity 通过
```

目标：

```text
maximize nDCG@10
subject to:
  Recall@10 不下降
  latency 不超预算
  noise rate 不上升
```

离散/路由参数不交给 BO。

---

## 5. 上线闸门

任何来源的候选都必须经过：

```text
1. 固定 dev / held_out，不混用
2. baseline parity
3. 指标 + 置信区间
4. 分 query_type / 领域看回归
5. 人工复核错误样例
6. 配置版本归档
7. 人工审批
```

禁止：

```text
自动热更新
LLM 直接改参数
BO 直接上线
用 held_out 反复调参
```

---

## 6. 当前决策

```text
方案：DEFERRED
不实现 LLM 诊断
不引入 BO
不接基座
```

先做：

```text
P3.1 对 S1 held-out 的 9 个非零变化样例
     做 query_type / failure_type 人工分类
P3.2 定义参数 schema / allowlist / 边界
P3.3 人工标 50 个 bad case
P3.4 测 LLM 诊断准确率
```

---

## 7. 回看触发条件

满足以下条件再重新评估：

```text
[ ] S1 扩展到 >=100 dev 题
[ ] held_out >=30 题
[ ] 至少 3 类 query_type 有独立样本
[ ] 确定性 failure taxonomy 已跑通
[ ] LLM 诊断在人工标注上达到可接受 precision
[ ] 已锁定 2–3 个连续参数
```

未满足前：

```text
LLM 诊断和 BO 都只保留为方案
不进入主链路
```

---

## 8. 一句话

```text
LLM 适合提出“为什么”
BO 适合在确定维度上找“多少”
规则和评测负责判断“对不对”
```

三者顺序不能反。
