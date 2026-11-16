# CodeRAG 功能缺口审计

> 日期：2026-11-16  
> 范围：现有代码检索系统 → 可用 codeRAG  
> 结论：检索核心已有；缺的是“仓库导航、上下文打包、增量同步、回答层”

---

## 0. 先分清两个目标

```text
code search
  找到文件/符号/代码片段

codeRAG
  检索 + 仓库上下文 + 证据 + 可引用回答
```

当前系统：

```text
code search：基本可用
codeRAG：缺上下文/回答层
```

---

## 1. 现有能力

| 能力 | 状态 | 位置 |
|---|---|---|
| BM25 检索 | 有 | `code_rag/bm25.py` |
| repo-map rerank | 有 | `code_rag/rerank.py` |
| Zoekt regex/symbol | 有 | `code_rag/zoekt.py` |
| 源码链接 | 有 | `code_rag/source_link.py` |
| 查询日志/反馈 | 有 | `code_rag/feedback.py` |
| 健康检查 | 有 | `scripts/code_health.py` |
| 增量接入 CLI | 有 | `scripts/code_onboard.py` |
| repo map/trace API | 有 | `code_rag/api.py` |
| 文件树/符号大纲 | 无 | — |
| 上下文包 API | 部分 | `code_rag/context.py`，未接 HTTP |
| 回答层/引用校验 | 无 | — |
| Git 自动同步 | 无 | 手动 CLI |
| 库列表 API | 无 | UI 手填 library_id |
| 指标监控 | 无 | 只有 CLI 健康检查 |

---

## 2. P0：不做就不算可用 codeRAG

### 2.1 仓库导航

缺失：

```text
文件树
符号大纲
面包屑
```

实现：

```text
GET /libraries/<id>/tree?path=&snapshot_id=
  code_files 按 path 前缀查

GET /libraries/<id>/outline?path=
  code_symbols 按 path 查
```

UI：

```text
左侧懒加载文件树
右侧符号列表
点击符号 -> 搜索结果/源码行
```

验收：

```text
任意文件可展开
符号可点击
路径/行号可跳转
```

### 2.2 上下文包（CodeRAG 的核心）

缺失：

```text
检索结果只有 snippet
没有 imports/callers/callees/tests
```

实现：

```text
POST /libraries/<id>/context
  unit_id
  max_tokens

复用 code_rag/context.py
  parse_imports
  code_edges
  邻接扩展
  token budget
```

返回：

```text
target unit
imports
callers
callees
tests
related paths
```

验收：

```text
给定 unit_id 返回可读上下文
不超过预算
无跨库泄漏
```

### 2.3 增量同步自动化

缺失：

```text
现在是手动 code_onboard.py
没有 webhook/poll
没有失败重试
```

实现：

```text
Git webhook / 定时 poll
  -> commit 变化
  -> ingest
  -> resolve
  -> BM25 sync
  -> Zoekt shard 原子替换
  -> health check
  -> 失败回滚 active snapshot
```

验收：

```text
新 commit 自动进入 active snapshot
旧 snapshot 可回滚
失败不破坏现有索引
```

### 2.4 库列表/状态

缺失：

```text
UI 手填 library_id
没有 /libraries 列表
```

实现：

```text
GET /api/code/libraries
  code_sources + code_snapshots + units
```

验收：

```text
下拉选库
显示 active snapshot / units / coverage
```

### 2.5 查询解析

缺失：

```text
用户要自己切 regex 模式
path/language 过滤靠手填
```

实现：

```text
query parser:
  re:...       -> Zoekt regex
  path:...     -> Zoekt file:
  lang:...     -> Zoekt lang:
  sym:...      -> Zoekt symbol
  其他          -> BM25 + map
```

验收：

```text
自然语言默认
显式语法可覆盖
非法 regex 有错误提示
```

---

## 3. P1：质量与闭环

### 3.1 回答层

如果目标是 codeRAG 问答：

```text
检索 top-k
-> context pack
-> LLM 只基于证据回答
-> 引用校验
```

必须：

```text
每个结论有 unit_id/source_url
没有证据就拒答
不允许编造文件/行号
```

这是新层，不是当前 BM25 能替代的。

### 3.2 反馈回归

已有：

```text
feedback -> bad case -> eval cases
```

还缺：

```text
每周跑反馈回归
bad case 分桶
上线前 gate
```

### 3.3 排序

已有：

```text
BM25 + repo-map
```

可加：

```text
symbol exact boost
path/language prior
RRF
```

不建议现在上 learned reranker。

### 3.4 评测

已有：

```text
CoIR 官方全量
本地 held-out
feedback
```

还缺：

```text
真实用户 query 分布
每库 per-language 指标
空结果率/点击率
```

---

## 4. P2：规模化与运维

### 4.1 1M 文件树

现实：

```text
P95 6.15s
过滤后 100k 8–14x
1M 未恢复
```

需要：

```text
真实仓库 clone
分片策略
查询收窄
ES/OpenSearch 评估
```

不要：

```text
拿 100k 外推 1M
```

### 4.2 监控

需要：

```text
qps / p50 / p95 / error
empty rate
index age
feedback rate
```

实现：

```text
Prometheus metrics
Grafana dashboard
告警
```

### 4.3 安全

已有：

```text
workspace/library auth
secret scan
license
```

还缺：

```text
审计日志导出
repo 权限同步
敏感查询脱敏
```

---

## 5. 推荐顺序

```text
P0.1 库列表 + 文件树 + 符号大纲
P0.2 context pack API
P0.3 Git 自动同步
P0.4 query parser
P1.1 回答层（若目标是问答）
P1.2 反馈回归 gate
P2   1M/监控
```

---

## 6. 不建议现在做

```text
微调
learned reranker
再换 embedding 模型
把 ES 接生产
继续堆 1M 文件数
```

这些都解决不了“上下文/同步/回答”缺口。

---

## 7. 一句话

```text
现在的系统是“代码搜索引擎”
不是完整 codeRAG
```

补齐顺序：

```text
导航 -> 上下文 -> 增量 -> 回答
```

---

## 8. 相关

- `CodeRAG-final-report.md`
- `CodeRAG-productization-plan.md`
- `code_rag/context.py`
- `code_rag/api.py`
- `scripts/code_onboard.py`
- `scripts/code_health.py`
