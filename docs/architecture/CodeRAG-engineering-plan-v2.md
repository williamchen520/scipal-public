# CodeRAG 工程计划表 v2

> 日期：2026-11-15  
> 修订：用 CoIR/CodeSearchNet/RepoBench 等公开标准替换自造 0.85  
> 范围：不做微调；扩库只做必要规模，不作为主目标

---

## 1. 为什么改 v1

v1 的问题：

```text
file@1 >= 0.85 是本项目自定
无外部 benchmark 依据
C2 存在看到 0.80 后写门槛的问题
```

v2 改为：

```text
公开 benchmark + 统一指标 + 固定 split + baseline 对比
```

## 2. 评测契约

### 2.1 外部可比

| 任务 | Benchmark | 主指标 |
|---|---|---|
| 函数级 NL→code | CodeSearchNet / CoSQA | MRR@10 |
| 多任务代码检索 | CoIR 子集 | nDCG@10、Recall@100、MAP@100 |
| 仓库级补全 | RepoBench | EM / Edit Similarity |
| 端到端 RAG | CodeRAG-Bench | 任务相关指标 |

优先做：

```text
CoIR 子集
CodeSearchNet / CoSQA 子集
```

### 2.2 本地评测

```text
每库 20 条 gold
同一套 nDCG@10 / MRR@10 / Recall@k
per-library + 置信区间
```

### 2.3 不使用

```text
统一 file@1 >= 0.85
跨 benchmark 横比
事后改门槛
```

## 3. 当前基线（自建集，仅内部参考）

```text
10 主库 / 17,537 units / coverage 100%
PR body 人工 file@1 0.35
Python 手工 file@1 0.50
跨库 symbol file@1 0.80
repo map file@1 0.65
```

注意：

```text
这些是自建集，不是 CoIR/CodeSearchNet
不能和公开论文分数比较
```

---

## 4. 工作流

| ID | 工作流 | 目标 | 交付 | 验收 | 状态 |
|---|---|---|---|---|---|
| W0 | 评测适配 | 接入公开 benchmark | CoIR/CodeSearchNet adapter、固定 split、baseline | ES 官方 14,918：nDCG@10 0.7757，90s | 完成 |
| W1 | 库基线 | 10 库可评测 | license/coverage/per-library gold | 10 库；coverage 100%；每库 20 条 | 完成 |
| W2 | 索引完整性 | 符号/图可解释 | code_symbols、import/call、coverage health | 内部 import 99.4%+；4 条例外 | 完成 |
| W3 | 结构上下文 | 跨文件上下文 | repo map、import/call expansion | dev 0.855/holdout 0.819；P95 386ms | 完成 |
| W4 | 检索管线 | BM25 默认 + 符号/图 | BM25 后端、同步、回退 | 生产后端=bm25；hybrid 实验（冷启动问题） | 完成 |
| W5 | 决策 | 是否保留 codeRAG | 报告、Go/No-Go | 无提升则接受实验状态 | 完成（实验功能） |
| W6 | 模型 | 不启动 | — | — | 不做 |

## 5. 各阶段说明

### W0 评测适配（最高优先）

```text
下载 CoIR / CodeSearchNet 子集（先核 license）
按官方 query/corpus/qrels 构建
复现 BM25 / 现成 embedding baseline
记录 nDCG@10、MRR@10、Recall@100
```

不在这一步调 codeRAG。

### W1 库基线

保留当前 10 库：

```text
17,537 units
coverage 100%
```

每库 20 条 gold；先只做评测，不扩 100。

扩库条件：

```text
W0 复现完成
W4 有可测收益
才考虑 25 库
```

### W2 索引完整性

```text
code_symbols 与 code_units 同步
import/call 边可审计
embedding coverage/degraded
```

不做：

```text
FTS 除非公开 benchmark 证明有效
继续手写 boost
```

### W3 结构上下文

```text
query-aware repo map
import/call 扩展
token budget
```

验收看端到端：

```text
nDCG@10 / MRR 是否提升
不是看 map file@1 单指标
```

### W4 检索管线

```text
exact symbol/prefix
BM25/trigram
embedding 召回
图上下文
```

验收：

```text
相对 baseline 的提升
exact symbol 不下降
p95 <2s
```

不设统一绝对阈值。

### W5 决策

```text
如果标准 benchmark 和本地 gold 都没有提升：
接受 codeRAG 为实验功能
不部署、不扩库
```

### W6 不做

```text
不做 embedding/reranker 微调
不做代码领域训练
不把真实日志方案作为当前路线
```

原因：

```text
用户已明确不接受 B 方案的规模/成本
```

## 6. 两周 Sprint

| 天 | 任务 | 产出 |
|---|---|---|
| D1–3 | CoIR/CodeSearchNet 子集 + license | 数据卡 |
| D4–5 | adapter + baseline | 复现报告 |
| D6–7 | 10 库 per-library 20 条 | 本地 baseline |
| D8–9 | 索引/图补齐 | coverage/edge 报告 |
| D10 | 结构上下文 A/B | nDCG/MRR |
| D11–12 | 复测 + 报告 | Go/No-Go |
| D13–14 | 决策 | 扩库或停止 |

## 7. 停止条件

```text
公开 benchmark 无法复现 baseline -> 先修评测
本地 gold 标注一致性 <0.7    -> 重写指南
标准指标无提升                -> 停止工程冲刺
p95 >2s                      -> 先修性能
```

## 8. 结论

```text
v2 不再追求自造 0.85
改为公开 benchmark + 本地 gold
不做微调
扩库不是主目标
```

## 9. 补充指标（延后，不作为当前门槛）

| 指标 | 适用 | 当前是否使用 | 备注 |
|---|---|---|---|
| Pass@K | 代码生成/补丁 | 否 | 需要可执行测试；当前是检索任务 |
| AST 匹配 | 结构/翻译 | 否 | 结构≠语义，易高估 |
| CodeBLEU | 生成回归 | 否 | 参考代码 proxy，不是正确性 |

原则：

```text
先在 W0–W5 把检索评测做完
再决定是否做代码生成层
不把 Pass@K/AST/CodeBLEU 混入检索门槛
```

未来若做生成：

```text
主指标 pass@1（不是 pass@K）
AST/CodeBLEU 仅诊断
必须有真实测试 + 沙箱
```

## 10. v3 调整：BM25-first

```text
L0  BM25 / trigram / symbol   默认
L1  AST 单元                  保留
L2  import/call 图            保留
L3  repo map                  辅助上下文
L4  embedding                 仅补充召回
L5  codeRAG 模型              实验，不主排序
```

工作流修订：

| ID | 工作流 | 验收 | 状态 |
|---|---|---|---|
| W2 | 索引完整性 | BM25 同步 + 符号/图 | 进行中 |
| W4 | 检索管线 | BM25 默认；codeRAG 不主排序 | 进行中 |
| W6 | 模型 | 不做 | — |

原则：

```text
BM25 是地基，不是临时 baseline
codeRAG 保留为实验/图导航
不做微调
```

## 11. v4：1M + Zoekt

用户决策：

```text
目标 1,000,000 units
接受 Go 服务
license 允许
语义作为辅助
```

架构：

```text
L0a BM25 / ParadeDB
L0b Zoekt regex/symbol
L1  AST
L2  graph
L3  repo map
L4  embedding 辅助
```

Pilot：

```text
10 库 / 7,533 files / 115.3MB shards
regex ~92ms / symbol ~215ms
```

状态：

```text
Zoekt 可用于 regex/symbol
1M 压测/独立盘/服务化未完成
```
