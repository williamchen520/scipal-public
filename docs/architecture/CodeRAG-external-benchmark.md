# CodeRAG 外部方案对照

> 日期：2026-11-15  
> 目的：用公开的工业实现和论文校准 SciPal codeRAG，不靠猜  
> 结论：SciPal 应先补“符号/仓库图/结构检索”，而不是继续换通用 embedding 或 reranker

---

## 1. 参考对象

| 方案 | 公开做法 | 对 SciPal 的意义 |
|---|---|---|
| GitHub Blackbird | 自建代码搜索索引，核心是 trigram/正则/符号检索，不是纯向量 | 代码检索的第一层应是词法/符号索引 |
| Sourcegraph Cody | code graph + 搜索 + 语义上下文 | 跨文件关系不能只靠 chunk 相似度 |
| Cursor | 代码库索引 + Merkle 树同步 + embedding | 增量同步和索引新鲜度是产品能力 |
| Aider repo map | tree-sitter 提取定义/引用，图排序后按 token 预算选文件 | 仓库地图比“top-k 片段”更接近真实任务 |
| Continue | embedding + full-text + 可配置 rerank | 混合检索是标配，但不是随便加 cross-encoder |
| Greptile | graph-based codebase context | 图上下文是代码 RAG 的差异化能力 |
| CodeRAG-Bench | 代码检索基准，检索对生成不是单调增益 | 必须按任务/来源评估，不能只看一个 R@10 |
| RepoBench | 仓库级补全/跨文件上下文基准 | 评测应覆盖跨文件，而不是单文件符号 |

官方来源：

- [GitHub: The technology behind GitHub’s new code search](https://github.blog/engineering/architecture-optimization/the-technology-behind-githubs-new-code-search/)
- [Sourcegraph: Code graph context](https://sourcegraph.com/docs/cody/core-concepts/context)
- [Cursor: Secure codebase indexing](https://cursor.com/blog/secure-codebase-indexing)
- [Aider: Repository map](https://aider.chat/docs/repomap.html)
- [Continue: Custom code RAG](https://docs.continue.dev/guides/custom-code-rag)
- [Continue: Embed role](https://docs.continue.dev/customize/model-roles/embeddings)
- [Greptile: Graph-based codebase context](https://www.greptile.com/docs/how-greptile-works/graph-based-codebase-context)
- [CodeRAG-Bench (NAACL 2025 Findings)](https://aclanthology.org/2025.findings-naacl.176/)
- [RepoBench](https://arxiv.org/abs/2306.03091)

---

## 2. 这些方案的共同点

### 2.1 词法/符号检索不是“落后方案”

GitHub 的代码搜索以 trigram/正则为底层，Sourcegraph 有符号/代码图，Aider 用 tree-sitter 标签。  
它们都不是“把代码切 chunk 后只做向量”。

对 SciPal：

```text
当前：vector(top40) + trigram(top40) + exact + 手写 symbol boost
问题：没有独立的符号索引/大小写折叠/前缀/正则检索
```

### 2.2 仓库图/Repo Map 是核心上下文

Aider 的 repo map 不是返回最相似片段，而是：

```text
tree-sitter 提取定义/引用
-> 构图
-> 图排序
-> 按 token budget 选文件/符号
```

Sourcegraph 的 code graph 也是跨文件关系。  
SciPal 目前只有 AST 单元和 15.6% 的 Python call edge，trace 还是后置查询。

### 2.3 向量只是其中一层

Cursor/Continue 用 embedding，但它们同时有文件同步、全文检索、上下文选择。  
CodeRAG-Bench 也说明：检索质量/来源会显著影响生成，不能假设“上向量就好”。

### 2.4 增量同步是产品能力

Cursor 公开讲 Merkle 树同步；SciPal C2 已做 snapshot 复制，但没有 branch/PR/持续同步。

---

## 3. 为什么 SciPal 的 reranker 失败

我们试了：

```text
bge-reranker-base 重排 top30
file@1 0.35，P50 7.6s
```

原因不是“reranker 没用”，而是：

```text
候选生成弱：top30 里没有正确文件时，rerank 无法救
输入弱：query + 500 字 snippet，缺少符号签名/import/调用关系
模型不匹配：通用英文 reranker 不是代码/仓库级模型
评测小：20 条跨库样本，容易过拟合
```

这和 CodeRAG-Bench 的结论方向一致：先保证 retrieval/候选，再谈 rerank。

---

## 4. 建议的 SciPal 架构

### L0 符号/词法层（先做）

```text
symbol_name 规范化（camelCase/snake_case/大小写）
symbol 前缀/精确索引
trigram/正则
import/module 名
```

参考 GitHub Blackbird。

### L1 仓库地图层

```text
tree-sitter tags
-> 定义/引用图
-> PageRank/centrality
-> token budget 选择文件
```

参考 Aider repo map。

### L2 语义层

```text
embedding 只负责自然语言/概念召回
不作为唯一排序
```

参考 Cursor/Continue。

### L3 图扩展层

```text
imports/calls/contains
-> 邻接扩展
-> 带 snapshot 过滤
```

参考 Sourcegraph code graph。  
SciPal 现有 trace 可复用，但需要先提高 resolver 覆盖。

### L4 代码感知 rerank

```text
不要直接拿通用 bge-reranker 重排 snippet
先做 code-specific 训练/特征：
  symbol match
  path/module match
  graph distance
  import relation
  test/generated 降权
```

### L5 评测

```text
CodeRAG-Bench / RepoBench 任务
+ Scanpy / nf-core 两库分层
file@1/@3/@5
symbol@1/@5
trace precision
跨库 held-out
```

---

## 5. 对当前 SciPal 的具体判断

```text
C0 集成/隔离：方向正确，保留
C1 增量/快照：方向正确，保留
C2 跨 snapshot/secret/license/JS-TS：方向正确，保留
C3 手写权重：不应继续
C3 reranker：否决，不部署
```

CodeRAG 现状：

```text
实验可用
质量未验收
不能进入正式发布说明
```

## 6. 下一步优先级

```text
P0  独立符号索引 + 大小写/前缀/正则
P0  Aider 式 repo map（tree-sitter tags + 图排序）
P1  resolver 覆盖 + import graph
P1  CodeRAG-Bench/RepoBench 子集 + 两库分层评测
P2  代码感知 reranker/训练
```

这比继续调 `boost` 系数更符合公开工业实践。
