# CodeRAG 项目总结报告

> 日期：2026-11-16  
> 代码：`dev = a4d74cc`  
> 结论：检索功能可用；1M 文件树仍是研究问题，不是生产承诺

---

## 0. 执行摘要

```text
已完成
  BM25 + bm25_map 生产
  Zoekt regex/symbol
  源码跳转
  查询日志/反馈
  健康检查
  增量接入
  评测治理

已验证
  CoIR 官方全量 14,918：nDCG@10 0.7757 / 90s
  本地 held-out：0.8212，CI [0.0726, 0.2011]
  100k 文件过滤：P50 3.07s -> 0.21s

未完成/不宣称
  1M 文件树低延迟
  1M 文件树生产就绪
  独立外部复核
  通用质量保证
```

---

## 1. 两次评测事故

### 1.1 0.72 vs 0.75

```text
Chroma     Recall@10 0.750
pgvector   Recall@10 0.725
20 题内部评测
差点回滚整个迁移
```

结论：

```text
不是 0.72 可以接受
是 20 题单点差不足以做重大决策
```

### 1.2 0.85

```text
4afaa8e 首次写 E3 20 条 Hit@1 >= 0.85
4a45d57 看到 holdout 0.80 后写成门槛
```

结论：

```text
不是差 0.05
是把愿望值当行业标准
```

### 1.3 制度化

```text
评测 spec 预注册
spec hash
同 corpus baseline
held-out 只测一次
外部 benchmark 锚点
不设万能阈值
```

首次正式复验：

```text
spec hash facf02b0...
179 条 offset 40
BM25 0.6872
bm25_map 0.8212
delta +0.1341
95% CI [0.0726, 0.2011]
```

单人开发模式：

```text
owner-verified
不是 independent review
```

---

## 2. 检索结果

### 2.1 官方 benchmark

```text
CoIR / CodeSearchNet-python
Elasticsearch BM25
280,310 corpus
14,918 query
90.0s
```

| 指标 | 值 |
|---|---|
| nDCG@10 | **0.7757** |
| MRR@10 | **0.7580** |
| Recall@100 | **0.9053** |

说明：

```text
ES 仅用于离线评测
不接生产
```

### 2.2 本地 per-library

```text
10 库 / 200 条
```

| 方法 | file@1 | file@3 |
|---|---|---|
| BM25 | 0.670 | 0.790 |
| codeRAG | 0.675 | 0.755 |
| hybrid | 0.690 | 0.845 |
| bm25_map | **0.855** | **0.895** |

### 2.3 Held-out

```text
offset 20: bm25_map 0.819
offset 40: bm25_map 0.8212
```

### 2.4 分库互补

```text
Python: BM25 强
R/NF: codeRAG 强（symbol-smoke）
```

结论：

```text
不是“谁全面更好”
是不同 query 类型需要不同召回
```

### 2.5 Hybrid

```text
dev 200: hybrid 0.690
holdout 188: hybrid 0.686
```

问题：

```text
生产首查 22.4s（模型冷启动）
```

结论：

```text
hybrid 有提升
不做默认
```

---

## 3. 生产架构

```text
L0a  ParadeDB BM25 + bm25_map   默认
L0b  Zoekt                       regex / symbol
L1   AST / code unit             结构
L2   import/call 图              跨文件
L3   repo map                    上下文
L4   embedding                   辅助/实验
L5   codeRAG                     实验
```

当前：

```text
10 主库
17,537 units
coverage 100%
bm25_map P95 ~386ms
```

入口：

```text
BM25 + repo-map rerank
Zoekt regex/symbol
源码跳转
反馈闭环
```

---

## 4. 产品化

| ID | 工作 | 状态 |
|---|---|---|
| P0.1 | 接入清单 + 增量命令 | 完成 |
| P0.2 | 索引健康检查 | 完成 |
| P0.3 | Zoekt 原子重建 | 完成 |
| P0.4 | 真实 1M 仓库 | repo 级完成；文件级性能不合格 |
| P0.4c | 查询收窄 | 完成（过滤下推） |
| P0.4d | 100k 校准 | 完成 |
| P1.1 | UI 过滤/源码跳转 | 完成 |
| P1.2 | 反馈闭环 | 完成 |

### 4.1 反馈闭环

```text
search_events
search_feedback
event_id
结果不对/没找到/正确
bad case 导出
feedback_cases
```

### 4.2 健康检查

```text
active snapshot
units / files / symbols
BM25 一致性
内部 import 覆盖
stale 检测
```

### 4.3 原子 Zoekt

```text
staging 构建
校验
旧 shard 备份
原子替换
失败恢复
```

---

## 5. 1M 规模结论

### 5.1 Repo 级

```text
32,357 repos / 32,356 files
1M functions
index 38.3s
1,926MB
P50 234ms / P95 1.79s
```

### 5.2 文件级

```text
248,921 files
1M functions
source 2,366MB
index 322.2s
2,347MB
P50 1,507.5ms
P95 6,149.6ms
```

结论：

```text
能索引
不能生产
文件数是主因
```

### 5.3 100k 过滤校准

```text
100k Python functions / 21,586 files
index 47.1s / 270MB
broad P50 3,073ms / P95 3,691ms
file:src/ P50 210ms / P95 464ms
```

结论：

```text
过滤有效（8–14x）
1M 不能直接外推
```

---

## 6. 微调复审

```text
现在仍不微调
不是永远不做
```

条件：

```text
1. 语义查询成为核心
2. >=10k 高质量 query-code 对
3. 严格 held-out，不泄漏
4. 稳定超过 bm25_map
5. 接受 GPU/冷启动
6. license 合规
```

原因：

```text
当前差距主要不是模型不够强
是评测、数据、执行路径
```

---

## 7. Linux / HPC

### Linux

```text
本地 NVMe
PG/ParadeDB 数据目录
Zoekt 索引目录
共享存储只做备份
```

### HPC

```text
不要把 PG/Zoekt 放 Lustre/GPFS/NFS
服务节点 + 本地盘
计算节点通过 API 查询
Apptainer 只读镜像
```

---

## 8. 不能宣称的

```text
1M 文件树低延迟
1M 文件树生产就绪
通用 0.8212
独立外部复核
ES 生产替换 ParadeDB
微调有效
```

---

## 9. 下一步

```text
1. 真实仓库 clone，而不是函数聚合
2. 1M 分片/查询收窄
3. 收集真实反馈，建立回归集
4. Linux/HPC 部署验证
5. 再决定是否 ES/OpenSearch
```

---

## 10. 附录

- `CodeRAG-0.85-origin.md`
- `Evaluation-Governance.md`
- `CodeRAG-W0-coir-baseline.md`
- `CodeRAG-W5-status.md`
- `CodeRAG-repomap-rerank.md`
- `CodeRAG-hybrid.md`
- `CodeRAG-1M-repo-pilot.md`
- `CodeRAG-1M-filetree.md`
- `CodeRAG-100k-filter-calibration.md`
- `CodeRAG-productization-plan.md`
- `CodeRAG-production-finetune-review.md`
