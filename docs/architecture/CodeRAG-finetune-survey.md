# CodeRAG：大厂/开源是否微调检索模型

> 日期：2026-11-15  
> 问题：大厂和开源项目是否普遍用微调做 code RAG？  
> 结论：**不是普遍微调**；公开实现分成词法/图检索、定制 embedding、现成 embedding 三类

---

## 1. 调查表

| 项目 | 公开检索方式 | 是否微调检索模型 | 公开证据 |
|---|---|---|---|
| GitHub Blackbird | 专用代码搜索索引，trigram/正则/符号 | 否（不是 embedding 检索） | [GitHub Blog](https://github.blog/engineering/architecture-optimization/the-technology-behind-githubs-new-code-search/) |
| GitHub Copilot 语义检索 | 新 code embedding model | 自建/定制 embedding；公开页未给完整训练配方 | [GitHub Blog](https://github.blog/news-insights/product-news/copilot-new-embedding-model-vs-code/)、[InfoQ](https://www.infoq.com/news/2025/10/github-embedding-model/) |
| Cursor | custom semantic search + 代码库索引 | 公开材料强调 custom semantic search；未公开可复核的 fine-tune 细节 | [Cursor Blog](https://cursor.com/blog/semsearch) |
| Sourcegraph Cody | code graph + 搜索 + embeddings | 公开文档主要是配置/选用 embedding，不是公开 fine-tune 配方 | [Sourcegraph Embeddings](https://sourcegraph.com/docs/cody/embeddings) |
| Aider | tree-sitter repo map + 图排序 | 否（无 embedding/fine-tune） | [Aider Docs](https://aider.chat/docs/repomap.html) |
| Continue | embedding + full-text + rerank | 不要求微调；支持任意 embedding provider | [Continue Docs](https://docs.continue.dev/customize/model-roles/embeddings) |
| Greptile | graph-based codebase context | 公开文档未说明 fine-tune 检索模型 | [Greptile Docs](https://www.greptile.com/docs/how-greptile-works/graph-based-codebase-context) |
| CodeRAG-Bench | 代码检索基准 | 评测的是现有 retriever，不是要求微调 | [ACL Anthology](https://aclanthology.org/2025.findings-naacl.176/) |
| RepoBench | 仓库级补全基准 | 同上 | [arXiv](https://arxiv.org/abs/2306.03091) |

## 2. 三类做法

### A. 词法/符号/图检索（不微调）

```text
GitHub Blackbird
Aider repo map
Sourcegraph code graph
```

共同点：

```text
先把代码结构、符号、import、图关系做好
检索不依赖一个微调过的 embedding
```

### B. 定制 embedding（大厂有数据优势）

```text
GitHub Copilot 新 embedding model
Cursor custom semantic search
```

公开能确认的是“定制/自建 semantic retrieval”；  
公开材料不足以证明所有环节都是 fine-tune，也不足以外推到小团队。

### C. 现成 embedding + rerank（开源常见）

```text
Continue
多数 LlamaIndex/LangChain code RAG 示例
```

共同点：

```text
用现成 embedding provider
加全文/符号检索
加通用 reranker
不训练
```

## 3. 关键区分

```text
微调生成模型（Copilot/Codeium 等）
≠
微调检索模型（embedding/reranker）
```

公开讨论里经常把两者混在一起。  
“代码模型微调”很常见；“code RAG retriever fine-tune”不是默认做法。

## 4. 为什么大厂能定制

```text
海量 query-code 点击/采纳日志
跨仓库 hard negatives
在线 A/B 数据
专门的检索团队
```

这些条件 SciPal 当前没有：

```text
2 个主库
约 40 条 query 标签
无点击日志
```

## 5. 对 SciPal 的含义

```text
不能因为 GitHub/Cursor 定制 embedding
就推断 SciPal 也应该先微调
```

更合理的顺序：

```text
1. 结构检索/符号/图（已做）
2. 现成 embedding + 结构 rerank
3. 有真实 query 日志后，再考虑定制 embedding/reranker
```

## 6. 结论

```text
大厂：词法/图 + 定制 embedding 混合，定制不等于公开 fine-tune
开源：现成 embedding + 结构检索为主，微调是可选高级项
```

所以：

```text
微调不是 codeRAG 的默认答案
没有数据时更不是
```
