# CodeRAG 检索算法对比

> 日期：2026-11-15  
> 问题：有没有成熟的“代码结构检索算法”？各种算法怎么比？  
> 结论：有成熟的结构检索，但没有单一算法通吃；生产系统是分层混合

---

## 1. 先分类

| 类别 | 代表 | 主要信号 | 成熟度 |
|---|---|---|---|
| 词法/符号 | BM25、trigram、正则、symbol index | 标识符、路径、文本 | 工业成熟 |
| AST/结构 | tree-sitter、AST pattern、tree edit distance | 语法结构 | 工具成熟，语义检索弱 |
| 图 | call/import/PDG、RepoGraph、CodexGraph | 跨文件关系 | 研究/工业混合 |
| 稠密向量 | CodeBERT、GraphCodeBERT、UniXcoder、CodeT5 | 语义相似 | 函数级成熟，仓库级不足 |
| 混合 | BM25 + dense + RRF + rerank | 多信号 | 生产主流 |
| Agentic | grep/read/trace 工具循环 | 迭代证据收集 | 新兴，延迟高 |

---

## 2. 算法对比

| 算法 | 精确符号 | 自然语言 | 跨文件 | 冷启动 | 延迟 | 建索引成本 | 典型问题 |
|---|---|---|---|---|---|---|---|
| BM25/trigram | 强 | 中 | 弱 | 低 | 低 | 低 | 不懂同义/意图 |
| 正则/符号索引 | 很强 | 弱 | 弱 | 低 | 很低 | 低 | 不会语义扩展 |
| AST pattern/tree edit | 强（结构） | 弱 | 弱 | 低 | 中 | 中 | 不适合自然语言 |
| call/import graph | 中 | 弱 | 强 | 中 | 中 | 高 | 动态语言图不全 |
| GNN/图 embedding | 中 | 中 | 强 | 高 | 高 | 很高 | 数据/训练成本 |
| CodeBERT 类 dense | 中 | 强 | 中 | 中 | 中 | 中 | 长代码/仓库级弱 |
| Hybrid + rerank | 强 | 强 | 中/强 | 中 | 中 | 中 | 融合权重/候选质量 |
| Agentic grep/read | 强 | 强 | 强 | 低 | 高 | 低 | 多轮延迟/不稳定 |

说明：这是能力对比，不是同一 benchmark 的分数；不同论文数据集/任务不可直接横比。

---

## 3. 关键论文/基准

### 函数级语义检索

- [CodeSearchNet](https://arxiv.org/abs/1909.09436)
- [CodeBERT](https://arxiv.org/abs/2002.08155)
- [GraphCodeBERT](https://arxiv.org/abs/2009.08366)
- [UniXcoder](https://arxiv.org/abs/2203.03850)
- [CodeT5](https://arxiv.org/abs/2109.00859)

这些工作主要解决：

```text
自然语言 query -> 单个函数/代码片段
```

不是完整仓库级上下文。

### 仓库级/图检索

- [RepoGraph](https://arxiv.org/abs/2410.14684)
- [CodexGraph](https://arxiv.org/abs/2408.03910)
- [RepoBench](https://arxiv.org/abs/2306.03091)
- [CodeRAG-Bench](https://aclanthology.org/2025.findings-naacl.176/)

共同结论：

```text
仓库级检索/补全仍难
图/上下文选择比单点 embedding 更关键
```

### 工业实现

- [GitHub Blackbird](https://github.blog/engineering/architecture-optimization/the-technology-behind-githubs-new-code-search/)：trigram/符号
- [Sourcegraph code graph](https://sourcegraph.com/docs/cody/core-concepts/context)：代码图
- [Aider repo map](https://aider.chat/docs/repomap.html)：tree-sitter + 图排序
- [Continue](https://docs.continue.dev/guides/custom-code-rag)：hybrid

---

## 4. 结论：没有“结构检索一统天下”

```text
结构检索擅长：
  where is symbol X
  who calls X
  what imports X
  structural pattern

结构检索不擅长：
  “这个 pipeline 为什么这样设计”
  “哪个函数负责质量控制”
  “跨文件的任务流程”
```

所以生产系统是：

```text
符号/词法 -> 候选
图/repo map -> 上下文
dense -> 语义补充
rerank -> 只做代码感知重排
```

## 5. 对 SciPal 的选型

```text
L0  BM25/trigram/symbol       必须
L1  AST 单元/签名             已有
L2  import/call 图            已有部分
L3  query-aware repo map      已有初版
L4  dense embedding           只做召回
L5  code-aware rerank         有日志后再做
```

不建议：

```text
上 GNN
上大规模代码预训练
用通用 cross-encoder 重排
```

## 6. 一句话

```text
代码结构检索是成熟的“工具”，不是成熟的“通用语义检索”
真正有效的是分层混合，不是单算法
```
