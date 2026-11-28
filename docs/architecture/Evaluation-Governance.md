# 评测治理：两次阈值事件的制度化防复发

> 日期：2026-11-16  
> 事件：0.72 vs 0.75；0.85 门槛  
> 结论：问题不在数字，在评测流程

---

## 1. 两次事件

### 1.1 事件 A：0.72 vs 0.75

背景：

```text
PG 迁移 pgvector vs Chroma
20 题内部评测
Chroma     Recall@10 0.750 / nDCG@10 0.4961
pgvector   Recall@10 0.725 / nDCG@10 0.4847
```

当时的风险：

```text
差点因为 0.025 的差回滚整个迁移
```

复盘结论：

```text
20 题样本波动
差异不足以作为回滚依据
应看置信区间/显著性/外部评测
```

注意：

```text
不是说 0.72 可以接受
是说不能用 20 题的一个点做重大决策
```

### 1.2 事件 B：0.85

```text
4afaa8e 首次写 E3 20 条 Hit@1 >= 0.85
4a45d57 看到 holdout 0.80 后写成门槛
```

结果：

```text
围绕自造 0.85 反复调 codeRAG
忽略 BM25 baseline
直到官方 CoIR 全量才看清
```

官方全量：

```text
14,918 query
nDCG@10 0.7757
```

## 2. 共同模式

```text
1. 小样本
2. 自定/自选指标
3. 看到结果后再定门槛
4. 没有同 corpus baseline
5. 没有外部 benchmark 锚点
6. 决策压力大，急于要一个数字
```

两次都不是“模型差一点”，是：

```text
评测没有预注册
门槛没有外部依据
决策没有统计约束
```

## 3. 治理规则

### 3.1 评测规格先于运行

任何会影响发布/回滚的评测，必须先写：

```text
metric
dataset / corpus / qrels
split
sample size
baseline
threshold（如有）
confidence interval
decision rule
owner / reviewer
```

规格提交后才允许跑。

### 3.2 预注册哈希

```text
eval spec commit hash
-> 运行脚本记录 hash
-> 结果文件记录 hash
```

看到结果后改 spec：

```text
必须新开一次评测
不能覆盖原记录
```

### 3.3 双人复核

```text
owner 不能自己批准自己的门槛
至少一个 reviewer 检查：
  baseline 是否同 corpus
  sample 是否足够
  threshold 是否有外部依据
```

### 3.4 held-out 只测一次

```text
dev 调参
holdout 只测一次
测试后锁定，不再调
```

### 3.5 外部锚点

```text
CoIR / CodeSearchNet / RepoBench / 公开 leaderboard
至少一个
```

内部指标必须标注：

```text
不可对外比较
```

### 3.6 不设万能阈值

```text
0.72 / 0.75 / 0.85 都不是自然常数
不同任务不同指标不同门槛
```

发布门槛只能来自：

```text
外部 baseline
+ 置信区间
+ 业务容忍度
```

### 3.7 决策规则

回归判断：

```text
看 paired bootstrap / CI
不看单点差
```

提升判断：

```text
held-out 上稳定超过 baseline
不是 dev 上超过
```

## 4. 事件登记表

| ID | 事件 | 根因 | 修复 |
|---|---|---|---|
| E-001 | 0.72 vs 0.75 | 20 题小样本 + 单点决策 | 置信区间/外部评测 |
| E-002 | 0.85 | 自造门槛 + 看到结果再定 | 预注册/外部 benchmark |

以后新增：

```text
E-003 ...
```

## 5. 自动化检查

CI/脚本应拒绝：

```text
没有 baseline 的 eval
没有 spec hash 的 eval
没有 held-out 记录的 eval
threshold 在结果之后新增的 eval
```

## 6. 一句话

```text
0.72 vs 0.75 教的是“别用 20 题做重大决策”
0.85 教的是“别把愿望值当行业标准”
共同结论：
  先外部基准，后内部指标
  先 baseline，后模型
  先预注册，后跑数
```

## 7. 相关

- `PG-only迁移工作报告.md`
- `CodeRAG-0.85-origin.md`
- `CodeRAG-production-finetune-review.md`

## 8. 可执行检查

```text
python -m eval.eval_spec eval/specs/<spec>.json --write-hash <hash-file>
```

缺 baseline / external_anchor / heldout / reviewer 会返回：

```text
EVAL_SPEC_INVALID ...
```

示例：

```text
eval/specs/coderag-bm25-map-holdout.json
sha256 da611a8b...
```

## 9. 首次正式复验

```text
spec hash facf02b0...
179 条新 held-out
BM25 0.6872 -> bm25_map 0.8212
delta CI [0.0726, 0.2011]
```

PASS；但 reviewer 仍待独立复核。

## 10. 独立复核包

```text
CodeRAG-holdout40-review-packet.md
```

包含 hash、复跑命令、检查表、结论模板。  
owner 不能自审。
