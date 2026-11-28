# CodeRAG 搜索引擎与索引加速调查报告

> 日期：2026-11-16  
> 目的：为 SciPal 选择“现在够用、未来可扩展”的代码检索底座  
> 结论：当前保留 ParadeDB BM25；100k–1M units 再评估 Zoekt；不先上向量库/微调

---

## 1. 调查范围

```text
代码搜索索引：Zoekt、livegrep、OpenGrok、Hound
BM25/倒排：ParadeDB、BM25S、Tantivy、Quickwit
通用 IR：Lucene/Elasticsearch/OpenSearch
向量：pgvector、Qdrant、Milvus（仅补充召回）
```

不比较闭源实现细节；只比较公开的索引结构、适用规模和运维取舍。

---

## 2. 项目对照

| 项目 | 索引结构 | 加速点 | 适合规模 | 主要代价 |
|---|---|---|---|---|
| [Zoekt](https://github.com/sourcegraph/zoekt) | trigram 分片、内存映射 | 并行、正则、符号 | 100k–10M+ 文件 | 新服务、Go 运维 |
| [livegrep](https://github.com/livegrep/livegrep) | trigram/后缀 | 并行正则 | 中大型 | 生态较小 |
| [OpenGrok](https://github.com/oracle/opengrok) | Lucene 倒排 | 成熟全文 | 中大型 | 重、JVM |
| [Hound](https://github.com/hound-search/hound) | trigram | 轻量 | 小型 | 功能少 |
| [ParadeDB](https://github.com/paradedb/paradedb) | Postgres + BM25 | 事务内检索 | 10k–1M | 扩展受 Postgres |
| [BM25S](https://github.com/xhluca/bm25s) | 稀疏 BM25 | top-k、Python | 10k–1M | 自建服务 |
| [Tantivy](https://github.com/quickwit-oss/tantivy) | Rust 倒排 | 高性能 | 100k–10M | 自建 |
| [Quickwit](https://github.com/quickwit-oss/quickwit) | 分布式 Tantivy | 分片/云原生 | 大规模 | 运维复杂 |
| Lucene/Elasticsearch/OpenSearch | 倒排 + 向量 | 成熟生态 | 大规模 | 重、license |
| pgvector/Qdrant/Milvus | HNSW/IVF | 语义召回 | 10k–10M | 冷启动/召回互补 |

License 必须逐项核对；这里不把 license 当已确认结论。

---

## 3. 加速的真正来源

### 3.1 索引层

```text
trigram / 倒排
posting list 压缩
内存映射
分片
skip list
```

Zoekt 的核心不是“更聪明的模型”，是：

```text
trigram 分片 + 内存映射 + 并行
```

这对代码正则/符号搜索非常有效。

### 3.2 查询层

```text
exact symbol 先过滤
query 截断
top-k 限制
候选裁剪
缓存
并行 shard
```

### 3.3 模型层

```text
启动预热
独立 embedding 服务
query embedding 缓存
GPU/CPU 分离
```

SciPal 的 22s 首查不是检索算法问题，是：

```text
SentenceTransformer 冷加载
```

---

## 4. 取舍矩阵

| 维度 | ParadeDB BM25 | Zoekt | Quickwit/Tantivy | 向量库 |
|---|---|---|---|---|
| 当前 17.5k units | 足够 | 过重 | 过重 | 不必要 |
| 100k–1M | 可用但需调 | 强 | 强 | 补充 |
| 正则/符号 | 中 | 强 | 中 | 弱 |
| 语义查询 | 弱 | 弱 | 弱 | 强 |
| 事务/一致性 | 强 | 弱 | 弱 | 弱 |
| 运维复杂度 | 低 | 中 | 高 | 中 |
| 冷启动 | 无 | 无 | 无 | 有 |
| 与现有 Postgres | 天然 | 新服务 | 新服务 | 新服务 |

## 5. 对 SciPal 的判断

### 当前

```text
10 库 / 17,537 units
BM25 P95 ~110ms
```

结论：

```text
ParadeDB BM25 足够
不引入 Zoekt/Quickwit
不把向量当主索引
```

### 中期（100k–1M units）

```text
如果需要大量正则/符号搜索 -> Zoekt
如果需要分布式文本检索 -> Quickwit/Tantivy
如果仍在 Postgres -> 分区 + BM25 + 缓存
```

### 不建议

```text
先上向量库再补 BM25
用通用 reranker 替代索引
为 100 库提前引入分布式引擎
```

---

## 6. 决策建议

```text
1. 生产默认 BM25（已做）
2. 符号/图作为过滤和上下文
3. hybrid 仅实验，先解决冷启动
4. 规模到 100k+ 再评估 Zoekt
5. 不微调
```

## 7. 待讨论的取舍问题

1. 产品是否要求**正则/符号精确搜索**？  
   是 -> Zoekt 价值上升。
2. 规模目标是 10 万还是 100 万 units？  
   10 万 -> ParadeDB 可能够；100 万 -> 分片。
3. 是否接受多一个 Go 服务？  
   不接受 -> 继续 Postgres。
4. 语义查询是否是核心？  
   不是 -> 向量只做补充。
5. license/合规是否允许 AGPL/SSPL？  
   不允许 -> 排除部分引擎。

## 8. 参考

- [Zoekt](https://github.com/sourcegraph/zoekt)
- [livegrep](https://github.com/livegrep/livegrep)
- [OpenGrok](https://github.com/oracle/opengrok)
- [Hound](https://github.com/hound-search/hound)
- [ParadeDB](https://github.com/paradedb/paradedb)
- [BM25S](https://github.com/xhluca/bm25s)
- [Tantivy](https://github.com/quickwit-oss/tantivy)
- [Quickwit](https://github.com/quickwit-oss/quickwit)
- [CoIR](https://github.com/CoIR-team/coir)
