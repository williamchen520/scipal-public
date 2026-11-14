# S1.0 召回路径盘点

> 日期：2026-11-14  
> 范围：当前 `dev` 的检索入口与实现路径  
> 状态：完成  
> 结论：sentence-window 在 evidence 路径生效；QA/search 仍是 paragraph/paper 路径

---

## 1. 入口映射

| 入口 | 实际实现 | 主要检索单元 | sentence-window |
|---|---|---|---|
| `/api/search/hybrid` | `HybridRetriever` -> `HybridSearch.search_papers` + `OnlineSearcher` | paper / paragraph | 否 |
| `/api/search/online` | `OnlineSearcher` | 在线 paper | 否 |
| `/api/search/federated` | `FederatedRetriever` | main/bench paragraph | 否 |
| `/api/evidence/search` | `SentenceHybridRetriever`（默认） | sentence anchor | **是** |
| `/api/qa/ask` | `QAService` -> `UnifiedRetriever` | paragraph + seeds | 否 |
| `/api/qa/ask_async` | 同上 | paragraph + seeds | 否 |
| `/api/agentic/search` | `AgenticSearcher` -> `UnifiedRetriever` | paragraph + seeds | 否 |
| `/api/papers/<id>/graph` | `PGGraphTraverser` | cross_paper_index | 否 |

---

## 2. sentence-window 实际位置

默认：

```text
SCIPAL_EVIDENCE_BACKEND=sentence
```

`api_server.get_evidence_retriever()`：

```text
sentence -> SentenceHybridRetriever()
unified  -> UnifiedRetriever()
```

`SentenceHybridRetriever`：

```text
paragraph vector prior
+ sentence FTS
+ RRF-like fusion
+ cross-encoder rerank
+ build_context()
```

`build_context()`：

```text
anchor sentence 参与排序
window 只提供上下文
context_scored = False
section boundary 截断
logic terms 可拉入
max_chars 上限
```

所以：

```text
sentence-window 不是排序单元
它是“anchor 后处理”
```

---

## 3. QA/search 实际位置

`QAService` 注入的是：

```text
UnifiedRetriever
```

`UnifiedRetriever` 使用：

```text
HybridSearch paragraph candidates
+ rerank
+ sentence seeds（可选）
+ chunk
+ graph
```

sentence seeds：

```text
SCIPAL_SENTENCE_SEEDS=0   默认关闭
空值                      complex query 时 adaptive
1/all/on                  开启
```

即使开启，也只用 sentence FTS 去**找 paragraph**，不构建 sentence window。

结论：

```text
/qa/ask 不是 sentence-window 路径
```

---

## 4. HybridSearch 的 paper 路径

`HybridSearch.search_papers`：

```text
paper_collection 存在 -> paper vector
paper_collection 为空 -> 从 paragraph hits 聚合 paper
```

因此：

```text
本地 paper 搜索可能是 paragraph 派生
不是独立 paper embedding
```

---

## 5. 其他发现

### abstract_search

```text
AbstractSearch.available() = False
UnifiedRetriever 不再挂载
```

### summary vector

```text
SCIPAL_SUMMARY_VECTOR=1 才启用
默认关闭
```

### federated own

```text
FederatedRetriever own -> 空实现
```

### online

```text
D0 后 local/online 分桶
D5 后 search 自动入队 top N
```

---

## 6. S1 基线应该测什么

### 必测

```text
/api/evidence/search    sentence-window
/api/qa/ask             unified paragraph
/api/search/hybrid      local paper
```

### 对照

```text
SCIPAL_EVIDENCE_BACKEND=sentence
SCIPAL_EVIDENCE_BACKEND=unified
```

### 指标

```text
Evidence Recall@10 / @20
nDCG@10
MRR
citation coverage
answer support
P50/P95
```

---

## 7. 结论

```text
1. sentence-window 已经在 evidence 路径上
2. 它不参与 QA 主路径
3. 先比较 evidence=sentence vs unified
4. 暂不调 window 参数
5. QA 召回优化应走 UnifiedRetriever
```

## 8. 下一步

```text
S1.1 内部问题集
S1.2 公共集
S1.3 内部集
S1.4 window 消融（在 evidence 路径）
S1.5 failure taxonomy
S1.6 决策报告
```
