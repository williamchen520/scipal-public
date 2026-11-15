# CodeRAG 真实日志 / 人工 gold / 代码感知模型方案

> 日期：2026-11-15  
> 前提：当前真实 query file@1 0.35–0.45；10 库 / 17.5k units；RTX 4060 8GB  
> 原则：先日志与 gold，后模型；测试集只测一次；不拿开发集调参

---

## 1. 总体流水线

```text
产品日志
  -> 脱敏/采样
  -> 人工标注 gold
  -> hard negative 挖掘
  -> LTR / embedding / reranker
  -> 离线 held-out
  -> 影子模式
  -> A/B
```

任何一步缺失，都会退化成“拿小样本调权重”。

---

## 2. 真实 query 日志

### 2.1 记录什么

```text
query_id
session_id
user_hash（不存明文）
workspace_id
library_ids
query_text
created_at
retriever_version / index_snapshot
candidate_unit_ids（top 20）
clicked_unit_ids
selected_unit_id
copied / inserted
dwell_ms
follow_up_query
explicit_feedback（有用/无用）
```

### 2.2 怎么接

```text
在 /api/code/libraries/<id>/search 入口记录 query
返回结果时记录 candidate ids
前端点击/复制/插入时回传 event
不记录完整代码内容，只记录 unit_id
```

### 2.3 隐私与合规

```text
query_text 可能含代码/密钥 -> 入库前 secret scan + 脱敏
不把原始 query 发给第三方模型
日志与分析库分离
保留期默认 90 天
workspace 可关闭日志
访问审计
```

### 2.4 采样

```text
按 library / language / query 类型分层
每天 50–200 条
避免只采成功 query
保留失败/放弃 query
```

---

## 3. 人工 gold

### 3.1 标注 schema

```text
query_id
library_id
snapshot_id
query_text
relevant: [
  {path, symbol, grade: 0/1/2, reason}
]
alternative_paths
difficulty
ambiguity
annotator
confidence
split: train/dev/test
```

grade：

```text
2 = 直接回答
1 = 相关上下文
0 = 不相关
```

### 3.2 标注流程

```text
1. 给 annotator 看 query + 文件树 + top20 候选
2. 必须能打开文件确认
3. 允许多个 relevant path
4. 20% 双人标注
5. Cohen's kappa < 0.7 -> 重写指南
6. 争议由第三人裁决
```

### 3.3 数据量

| 阶段 | query | 用途 |
|---|---|---|
| Pilot | 200 | 验证标注一致性 |
| LTR | 500–1,000 | 结构特征排序 |
| Embedding | 1,000–3,000 | 对比学习 |
| Reranker | 2,000–5,000 | cross-encoder |

每条：

```text
1 positive + 3–5 hard negatives
```

### 3.4 防泄漏

```text
按 repo/commit 切分，不按 query 随机切
同一 PR/issue 不跨 train/test
test 只测一次
```

---

## 4. Hard negatives

来源：

```text
当前 search top20 中不相关的
同 symbol 但错误文件
同路径前缀但错误模块
跨库相似实现
BM25 高但语义错的
```

不要：

```text
只用随机负样本
只用测试集负样本
```

---

## 5. 代码感知模型

### 5.1 先 LTR（最便宜）

特征：

```text
normalized symbol exact/prefix
symbol token overlap
path/module overlap
unit_type
test/generated/vendored
import/call graph degree
candidate rank/score
```

模型：

```text
LambdaMART / logistic regression
```

优点：

```text
CPU 可训
可解释
不需要 GPU
```

### 5.2 再 embedding 微调

候选模型：

```text
bge-small/base
CodeBERT / GraphCodeBERT / UniXcoder
jina-code 类（先核对 license/维度）
```

输入：

```text
symbol + path + signature + docstring + code[:1200]
```

目标：

```text
InfoNCE / triplet
query -> positive unit
```

8GB 约束：

```text
LoRA / 冻结底层
batch 8–16
gradient accumulation
```

### 5.3 再 reranker 微调

```text
query + candidate symbol/path/docstring
二分类 relevant / not
```

注意：

```text
不要直接拿通用 bge-reranker 上
之前实测 0.35–0.40，比 baseline 差
```

### 5.4 部署

```text
模型版本 env
embedding cache
top-k 裁剪
CPU/GPU fallback
p95 < 2s
影子模式先不切流量
```

---

## 6. 评估

离线：

```text
file@1/@3/@5
symbol@1/@5
MRR / nDCG
per-library
p95 latency
```

在线：

```text
点击率
选择率
复制/插入率
follow-up 率
放弃率
```

门禁：

```text
离线 file@1 相对 baseline +5 点
p95 < 2s
exact symbol 不下降
新 held-out 只测一次
```

---

## 7. 6 周执行表

| 周 | 任务 | 产出 |
|---|---|---|
| W1 | 日志 schema + 脱敏 + 采样 | 可查询日志 |
| W2 | 标注 UI + 指南 + 200 条 pilot | kappa 报告 |
| W3 | 500–1k gold + hard negatives | 训练集 |
| W4 | LTR 基线 | 离线指标 |
| W5 | embedding/reranker 微调 | 对比报告 |
| W6 | 影子模式 + 决策 | Go/No-Go |

Go：

```text
file@1 +5 点
p95 <2s
跨库不劣化
```

No-Go：

```text
停，不部署
```

---

## 8. 人员与成本

```text
1 后端/检索工程师
1 标注/数据工程（可兼职）
0.5 产品/领域专家
GPU：4060 8GB，3–6 天
```

最大成本不是 GPU，是 **标注和 query 采样**。

---

## 9. 结论

```text
先做日志 + 200 条 gold，验证标注一致性
再做 LTR
最后才 embedding/reranker 微调
```

不要：

```text
拿 20 条手工集训练
用通用 reranker 直接上
没有 test 就调参
把合成 query 当真实日志
```
