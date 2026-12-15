# RAG 引擎与实例边界决策纠正表（D-RAG-001）

> 日期：2026-12-15  
> 状态：accepted  
> 关联计划：`03-bio-platform-knowledge-execution-plan.md`  
> 目的：纠正“同一套系统逻辑”的歧义，明确引擎代码复用与实例/数据/链路隔离的边界。

---

## 1. 背景

此前讨论中出现了几个容易混淆的表述：

```text
同一套系统逻辑
同一套 RAG 基础设施
不把说明文档和科研文献混在一起
```

这些表述在实现层可能被理解为：

```text
A. 共用同一个 gateway，下面两套独立实现
B. 共用同一个 RAG 服务，同一个数据库，两个 collection
C. 共用同一个数据库，靠 source_kind 过滤
D. 共用同一套引擎代码，但 tool_docs 和 literature 是两个独立实例
```

最终确认的决策是 **D**。

这不是谁表述失误的问题；更根本的原因是“同一套”可以指代码、进程、数据、索引或链路。本表把这些层级分开钉死。

## 2. 术语

```text
RagEngine
  一套可复用的建库/检索引擎代码和接口
  ingest / chunk / embedding / index / hybrid search / rerank / citation

RagInstance
  引擎的一次独立部署/运行实例
  有独立 DSN、schema、tables、index、provider、route、配置和链路状态

RagCollection
  同一实例内的逻辑集合
  本决策不把 tool_docs 和 literature 放在同一实例里
```

## 3. 决策纠正表

| ID | 之前实现/理解 | 纠正后的决策 | 状态 |
|---|---|---|---|
| D-RAG-001 | 通过 gateway/证据协议统一，工具文档使用 docs_rag 自己的引擎 | 共用的应是文献 RAG 的建库逻辑和检索引擎 **代码**，不是共享运行实例 | accepted |
| D-RAG-002 | 工具文档和文献是同一 RAG 基础设施下的两个 provider | tool_docs 和 literature 各自是独立 RagInstance | accepted |
| D-RAG-003 | 工具文档入库 docs_rag 的 documents/chunks/embeddings | tool_docs 使用独立 DB、独立 schema/tables、独立 index | accepted |
| D-RAG-004 | 同一 gateway 路由到 docs_search / evidence_search，视为已分离 | gateway 可以共享，但建库链路、检索链路、生成链路必须独立 | accepted |
| D-RAG-005 | source_kind / tool_id 过滤足以隔离 | source_kind 只是元数据，不能替代独立数据库/索引/链路 | accepted |
| D-RAG-006 | 现在 docs_rag 里的 Scanpy/CADD 入库可以继续生产使用 | 当前 docs_rag 实现是原型；K2.1/K2.2 文档需按本决策重做/重入库 | accepted |
| D-RAG-007 | 可以共享同一个向量表/embedding 表 | 禁止共享 tables、index、embedding、缓存和运行状态 | accepted |
| D-RAG-008 | 可以让工具文档结果参与论文检索的融合排序 | 禁止跨实例查询、跨库合并分数、让一个引擎读取另一个引擎的数据 | accepted |

## 4. 允许共享什么

```text
RagEngine 源代码/包
接口与配置规范
测试
构建工具
embedding 模型文件（只读）
citation/evidence 协议
审计事件格式
```

不共享：

```text
运行进程
DSN
schema/tables
chunks
embeddings
vector index
检索缓存
生成任务状态
provider/runtime 实例
```

## 5. 目标形态

```text
RagEngine（公共代码/模板）
  ├─ literature instance
  │    DB: literature DB
  │    schema/tables: literature 专用
  │    index: 论文段落索引
  │    provider: literature
  │    route: evidence_search
  │    chunking: paper paragraph
  │    build chain: separate
  │    retrieval/generation chain: separate
  │
  └─ tool_docs instance
       DB: tool docs DB
       schema/tables: tool docs 专用
       index: 工具文档索引
       provider: tool_docs
       route: tool_doc_search
       chunking: heading / section / parameter block
       build chain: separate
       retrieval/generation chain: separate
```

控制面可以有一个统一 Gateway 做路由，但不得做跨实例混合检索或融合分数。

## 6. 对当前实现的判定

当前 K2.1/K2.2：

```text
docs_rag/
  ingest.py
  search.py
  api.py
  schema
```

是把工具文档写入 docs_rag 自己的实现，属于**原型验证**，不是最终架构。

需要返工：

```text
1. 从文献 RAG 抽取共享 RagEngine
2. 通过同一份 engine 模板创建 tool_docs 独立实例
3. 工具文档使用独立 DB / schema / tables / index / provider / route
4. 重新入库 Scanpy / CADD 文档
5. ToolInspector 只查询 tool_docs 独立实例
6. literature 实例保持独立，不受影响
```

## 7. 验收

```text
两个实例使用同一份 engine 代码/版本
两个实例 DSN 不同
两个实例 schema/tables/index 不同
两个实例 provider/route 不同
没有跨库查询
没有合并分数
tool_docs 检索结果不能来自 literature 表
literature 检索结果不能来自 tool_docs 表
共享 gateway 不改变隔离边界
```

## 8. 下一步

```text
D-RAG-001 accepted
K2.1R: 抽取共享 RagEngine
K2.2R: 创建独立 tool_docs instance
K2.3R: 重新入库 Scanpy/CADD
K2.4: ToolInspector 接入独立 tool_docs provider
K3: human review / approved ToolContract
```
