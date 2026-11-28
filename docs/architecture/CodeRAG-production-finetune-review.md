# CodeRAG 生产取舍、扩展预案与微调复审

> 日期：2026-11-16  
> 范围：0.85 门槛复盘、生产方案、Linux/HPC 扩展、微调复审  
> 结论：生产保留 BM25 + repo-map + Zoekt；ES 只做离线评测；微调仍不优先

---

## 0. 执行摘要

```text
0.85 是自造门槛，不是行业标准
  -> 先有 E3 20 条 0.85 愿望值
  -> 看到 holdout 0.80 后写成门槛
  -> 导致长期围绕错误目标调参

生产当前
  -> ParadeDB BM25 + bm25_map
  -> Zoekt regex/symbol
  -> 10 库 / 17,537 units
  -> bm25_map P95 ~386ms

扩展
  -> Linux：本地 NVMe + 服务化
  -> HPC：不要把 PG/Zoekt 放 Lustre/GPFS
  -> 1M units：Zoekt 已做合成/真实函数容量测试
  -> 全量评测：ES _msearch 90s

微调
  -> 仍不优先
  -> 只在语义检索成为核心、且有标签/held-out 收益时再评估
```

---

## 1. 为什么一直在 0.85 打转

### 1.1 0.85 的来源

据 git 记录：

```text
4afaa8e  docs: audit code RAG implementation gaps
  首次写入：E3 20 条 held-out Hit@1 >= 0.85

4a45d57  docs: report code RAG independent holdout honestly
  看到 holdout file@1 = 0.80
  然后写成 file_hit@1 >= 0.85 门槛
```

关键问题：

```text
不是先有行业标准
是先写了一个愿望值
再在失败结果之后把它固化成门槛
```

### 1.2 为什么这个门槛不成立

```text
1. 20 条样本，统计功效不足
2. 一个 symbol 一条 query，覆盖不了真实查询分布
3. file@1 是自定指标，不是 CoIR/CodeSearchNet 官方指标
4. 没有同时报告 nDCG/MRR/Recall
5. 先看结果再定门槛，容易变成“追着数字跑”
6. 不同任务（检索/补全/生成）被一个 0.85 混在一起
```

行业里没有：

```text
“file@1 >= 0.85 才算 codeRAG 合格”
```

这个统一门槛。

### 1.3 0.85 导致的工程后果

```text
优化目标从“找对”变成“把 file@1 推到 0.85”
-> 反复调 codeRAG
-> 忽略 BM25 baseline
-> 直到官方 CoIR 全量才看清
```

官方 CoIR / CodeSearchNet-python 全量结果：

```text
ES BM25
14,918 query
nDCG@10    0.7757
MRR@10     0.7580
Recall@100 0.9053
90s
```

这和自造 file@1 不可直接比较，但至少是：

```text
公开 corpus
公开 qrels
全量 query
固定指标
```

### 1.4 正确的复盘结论

```text
0.85 不是“差 0.5 点”的问题
是评测体系错了
```

以后规则：

```text
1. 先接公开 benchmark
2. 先跑 baseline
3. 固定 held-out
4. 指标定义先写清
5. 不设万能阈值
6. 不用自造指标替代官方指标
```

---

### 1.5 防闭门造车机制（硬约束）

```text
1. 先外部 benchmark，后内部指标
   CoIR / CodeSearchNet / RepoBench 至少一个
2. 先 baseline，后模型
   BM25 / ES BM25 必须同 corpus 跑
3. 门槛预注册
   在看到结果前写清指标、样本、阈值
4. held-out 锁定
   只测一次，不用它调参
5. 自造指标必须标注“不可对外比较”
6. 报告置信区间/样本量，不只报一个点
7. 不设万能阈值；不追 0.85
8. 外部可复现
   脚本、corpus、qrels、随机种子公开
```

红线：

```text
看到结果后再改门槛 = 不允许
只跑自建 200 条就宣布达标 = 不允许
用自造 file@1 替代官方 nDCG = 不允许
没有 baseline 就说模型更好 = 不允许
```

---

## 2. 当前生产方案

### 2.1 架构

```text
L0a  ParadeDB BM25 + bm25_map   默认
L0b  Zoekt                      regex / symbol
L1   AST / code unit            结构
L2   import/call 图             跨文件
L3   repo map                   上下文
L4   embedding                  辅助/实验
L5   codeRAG                    实验
```

### 2.2 当前数据

```text
10 个主库
17,537 units
coverage 100%
```

### 2.3 质量

```text
200 条 per-library:
  BM25        file@1 0.670
  bm25_map    file@1 0.855
  holdout     file@1 0.819
  P95         385.9ms
```

注意：

```text
这是 10 库自建集
不是官方全量
不能外推为“通用 0.819”
```

### 2.4 官方评测

```text
CoIR / CodeSearchNet-python
ES BM25 全量 14,918
nDCG@10 0.7757
90s
```

ES 只用于离线评测，不接生产。

### 2.5 为什么不把 ES 接生产

```text
当前 17.5k units
bm25_map P95 386ms
ParadeDB 已在 Postgres 内
ES 多一个 JVM/集群/安全/升级
```

触发升级再考虑：

```text
units > 100k–1M
P95 > 1s
多租户/高 QPS
批量回填成为常态
```

---

## 3. Linux 服务器扩展预案

### 3.1 目标形态

```text
Linux + 本地 NVMe
  PostgreSQL/ParadeDB 数据目录
  Zoekt 索引目录
  ES/OpenSearch 可选
  对象存储/网络盘只放备份
```

### 3.2 目录建议

```text
/data/nvme/pgdata
/data/nvme/zoekt
/data/nvme/es         （如果启用）
/backup              网络存储/对象存储
```

### 3.3 容器

```text
Docker/Compose 可用
bind mount 是原生 Linux 路径
不要用 overlay 存数据库
```

### 3.4 规模门槛

| units | 方案 |
|---|---|
| <100k | ParadeDB BM25 + bm25_map + Zoekt |
| 100k–1M | 评估 ES/OpenSearch/Tantivy；Zoekt 分片 |
| >1M | 分片/分布式；独立索引节点 |

### 3.5 1M 实测

合成 1M units：

```text
100k files / 1M units
index 15.3s
85MB
P50 4.4ms / P95 28.3ms
```

真实函数 1M：

```text
CodeSearchNet 多语言
5,001 files
index 164.4s
573.9MB
P50 190.5ms / P95 1,475.9ms
```

结论：

```text
1M 可索引
宽正则 P95 接近 2s
真实仓库布局仍未验证
```

---

## 4. 超算（HPC）扩展预案

### 4.1 不要做什么

```text
不要把 PostgreSQL 数据目录放 Lustre/GPFS/NFS
不要把 Zoekt 索引放共享并行文件系统
不要在计算作业里初始化 DB
```

原因：

```text
fsync/锁/随机小 I/O 语义不匹配
mmap 行为不可靠
多节点并发写冲突
作业结束容器销毁
```

### 4.2 推荐形态

```text
服务节点/持久 VM：
  PG/ParadeDB
  Zoekt
  本地 NVMe
计算节点：
  通过 API 查询
  Apptainer/Singularity 只读镜像
  不直接跑 DB
共享存储：
  只放导出结果/备份
```

### 4.3 评测

```text
批量评测可以放计算节点
  ES _msearch / 离线索引
生产查询服务不要放共享盘
```

---

## 5. 重新审视微调

### 5.1 之前为什么拒绝

```text
微调属于费力不讨好
标注成本高
收益不确定
容易掩盖检索/评测问题
```

这个判断现在仍基本成立。

### 5.2 微调能解决什么

```text
能：
  语义 query -> code 的 embedding 对齐
  reranker 的 domain adaptation
  特定语言/框架的排序习惯

不能：
  替代 BM25 的词法精确性
  修复错误的评测集
  解决索引/延迟/运维
  保证 file@1 提升
```

### 5.3 当前证据

```text
codeRAG 1k: 0.617
BM25 1k:    0.670
bm25_map:   0.855 / holdout 0.819
hybrid:     0.686 / 冷启动 22s
```

结论：

```text
当前差距主要不是“模型不够强”
是检索目标/数据/执行路径
```

### 5.4 什么条件下才做

```text
1. 语义查询是核心需求，不是补充
2. 有 >=10k 高质量 query-code 对
3. 有严格 held-out，且不泄漏
4. 微调后在 held-out 上稳定超过 bm25_map
5. 能接受 GPU/服务化和冷启动成本
6. 有 license/合规
```

### 5.5 建议

```text
现在：不微调
优先：评测、数据、BM25/图/索引
以后：只做 embedding/reranker 微调
不做：用微调替代评测体系
```

### 5.6 复审结论

```text
不是“永远不微调”
是“现在没有证据支持微调能超过 BM25+map”
触发条件未满足前，不做
```

---

## 6. 最终取舍

```text
生产：
  ParadeDB BM25 + bm25_map
  Zoekt regex/symbol
  embedding 辅助
  codeRAG 实验

评测：
  ES BM25 全量
  不自造 0.85

扩展：
  Linux 本地 NVMe
  HPC 服务节点 + 本地盘
  共享存储只做备份

微调：
  暂不做
  条件满足再评估
```

## 7. 相关文档

- `CodeRAG-0.85-origin.md`
- `CodeRAG-W0-coir-baseline.md`
- `CodeRAG-W5-status.md`
- `CodeRAG-repomap-rerank.md`
- `CodeRAG-1M-pilot.md`
- `CodeRAG-search-engine-tradeoffs.md`
- `Evaluation-Governance.md`
